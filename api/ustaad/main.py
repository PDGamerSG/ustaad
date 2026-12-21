"""HTTP API. Every request carries its full state, so any instance can answer it."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from secrets import choice, token_urlsafe
from typing import Annotated, Literal, Self
from uuid import UUID, uuid4

from fastapi import (
    Depends,
    FastAPI,
    File,
    Form,
    Header,
    HTTPException,
    Request,
    UploadFile,
    params,
)
from fastapi.middleware.cors import CORSMiddleware
from pydantic import AfterValidator, AwareDatetime, BaseModel, Field, model_validator

from ustaad import fleet, insights, notices, offline, recalls, skills
from ustaad.auth import BRAND, TOKEN_SECONDS, Auth, TooManyAttempts
from ustaad.config import get_settings
from ustaad.engine import Answer, Diagnosis, Engine, Observations, Sign
from ustaad.language import LANGUAGES, Language, Understanding
from ustaad.limits import HOUR, Limiter, client_of
from ustaad.models import (
    Booking,
    BookingStatus,
    Case,
    Fault,
    Fleet,
    FleetCar,
    Knowledge,
    Mechanic,
    Notice,
    Outcome,
    Passport,
    Recall,
    RecallResult,
    Severity,
)
from ustaad.passport import OdometerDrop, parts_of, review
from ustaad.signals import Sample, evaluate, load_book, validate_book
from ustaad.store.base import Store
from ustaad.store.factory import open_store
from ustaad.urgency import LIKELY_CAUSE, judge
from ustaad.voice import Voice, VoiceError

MAX_AUDIO_BYTES = 10 * 1024 * 1024
BOOKING_DAYS = 7
MAX_OFFLINE_DAYS = 30
MAX_OPEN_BOOKINGS = 50
MAX_MECHANICS = 100
MAX_FLEET_CARS = 100
MAX_PAID_CALLS_PER_MINUTE = 30
# No letters or digits that look or sound alike on the phone.
CODE_LETTERS = "ACDEFHJKLMNPRTUVWXY34679"
LABOUR_PER_HOUR = 700  # illustrative, in rupees


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    app.state.store = open_store(settings)
    validate_book(load_book(), app.state.store.knowledge())
    app.state.language = Language(settings)
    app.state.voice = Voice(settings)
    app.state.auth = Auth(settings)
    app.state.limiter = Limiter()
    yield
    app.state.store.close()


app = FastAPI(title="Ustaad API", version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in get_settings().cors_origins.split(",")],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


def get_store(request: Request) -> Store:
    return request.app.state.store


def get_language(request: Request) -> Language:
    return request.app.state.language


def get_voice(request: Request) -> Voice:
    return request.app.state.voice


StoreDep = Annotated[Store, Depends(get_store)]
LanguageDep = Annotated[Language, Depends(get_language)]
VoiceDep = Annotated[Voice, Depends(get_voice)]


def get_auth(request: Request) -> Auth:
    return request.app.state.auth


AuthDep = Annotated[Auth, Depends(get_auth)]


def get_limiter(request: Request) -> Limiter:
    return request.app.state.limiter


LimiterDep = Annotated[Limiter, Depends(get_limiter)]


def get_client(request: Request, x_forwarded_for: Annotated[str, Header()] = "") -> str:
    peer = request.client.host if request.client else ""
    return client_of(x_forwarded_for, peer, get_settings().proxy_hops)


ClientDep = Annotated[str, Depends(get_client)]


def at_most(times: int, what: str, seconds: int = HOUR) -> params.Depends:
    def check(limiter: LimiterDep, client: ClientDep) -> None:
        if not limiter.allow(what, client, times, seconds):
            raise HTTPException(429, "too many requests, try again later")

    return Depends(check)


def may_use_paid(limiter: LimiterDep, client: ClientDep) -> bool:
    """Paid services have a limit per person and one for everybody together."""
    everybody = get_settings().paid_calls_per_hour
    return limiter.allow("paid", client, MAX_PAID_CALLS_PER_MINUTE, 60) and limiter.allow(
        "paid", "everybody", everybody, HOUR
    )


PaidDep = Annotated[bool, Depends(may_use_paid)]


def paid_only(paid: PaidDep) -> None:
    if not paid:
        raise HTTPException(429, "too many requests, try again later")


def signed_in_workshop(
    auth: AuthDep, store: StoreDep, authorization: Annotated[str, Header()] = ""
) -> str:
    workshop = auth.account(authorization.removeprefix("Bearer "))
    if workshop is None or workshop not in store.knowledge().workshops:
        raise HTTPException(401, "sign in as a workshop first")
    return workshop


WorkshopDep = Annotated[str, Depends(signed_in_workshop)]


def signed_in_brand(auth: AuthDep, authorization: Annotated[str, Header()] = "") -> None:
    if auth.account(authorization.removeprefix("Bearer ")) != BRAND:
        raise HTTPException(401, "sign in as the manufacturer first")


def brand_or_demo(auth: AuthDep, authorization: Annotated[str, Header()] = "") -> None:
    """Field data belongs to the manufacturer. Only the demo shows it to everyone."""
    if not auth.is_demo:
        signed_in_brand(auth, authorization)


def _known_language(lang: str) -> str:
    if lang not in LANGUAGES:
        raise ValueError(f"unknown language {lang}")
    return lang


Lang = Annotated[str, AfterValidator(_known_language)]


def _require(ids: list[str], known: dict, what: str) -> None:
    unknown = [i for i in ids if i not in known]
    if unknown:
        raise HTTPException(422, f"unknown {what}: {', '.join(unknown[:5])}")


def _check_observations(k: Knowledge, o: Observations) -> None:
    _require([o.variant_id], k.variants, "variant")
    _require(o.symptoms, k.symptoms, "symptom")
    _require(o.dtcs, k.dtcs, "fault code")
    _require([a.check_id for a in o.answers], k.checks, "check")


def _fault_of_variant(k: Knowledge, variant_id: str, fault_id: str) -> Fault:
    _require([variant_id], k.variants, "variant")
    _require([fault_id], k.faults, "fault")
    fault = k.faults[fault_id]
    if fault.applies not in k.variants[variant_id].tags:
        raise HTTPException(422, "this fault does not occur in this variant")
    return fault


# --- catalog -----------------------------------------------------------------


@app.get("/health")
def health(store: StoreDep, language: LanguageDep, voice: VoiceDep, auth: AuthDep) -> dict:
    return {
        "status": "ok",
        "store": store.name,
        "language_models": list(language.models),
        "can_translate": language.can_translate,
        "can_listen": voice.can_listen,
        "can_speak": voice.can_speak,
        "demo_sign_in": auth.is_demo,
    }


@app.get("/catalog")
def catalog(store: StoreDep, language: LanguageDep, lang: Lang = "en") -> dict:
    k = store.knowledge()
    names = language.localise([s.name for s in k.symptoms.values()], lang)
    asks = language.localise([c.ask for c in k.checks.values()], lang)
    symptom_names = dict(zip(k.symptoms, names, strict=True))
    return {
        "languages": [{"id": i, "name": n} for i, n in LANGUAGES.items()],
        "variants": [
            {
                "id": v.id,
                "model": v.model,
                "name": v.name,
                "planned": v.planned,
                "symptoms": [s.id for s in k.symptoms_for(v.id)],
            }
            for v in k.variants.values()
        ],
        "symptoms": [{"id": i, "name": n} for i, n in symptom_names.items()],
        "checks": [
            {"id": c.id, "ask": ask, "ask_en": c.ask["en"]}
            for c, ask in zip(k.checks.values(), asks, strict=True)
        ],
        "dtcs": [d.model_dump() for d in k.dtcs.values()],
        "workshops": [w.model_dump() for w in k.workshops.values()],
        "regions": [r.model_dump() for r in k.regions.values()],
    }


@app.get("/offline")
def offline_bundle(store: StoreDep, language: LanguageDep, lang: Lang = "en") -> dict:
    """The graph, what was learned and all text, for phones that lose the network."""
    return {
        "made_at": datetime.now(UTC),
        "catalog": catalog(store, language, lang),
        **offline.bundle(store.knowledge(), store.evidence(), language, lang, store.notices()),
    }


# --- diagnosis ---------------------------------------------------------------


class UnderstandIn(BaseModel):
    text: str = Field(min_length=1, max_length=2000)
    variant_id: str


@app.post("/understand")
def understand(
    body: UnderstandIn, store: StoreDep, language: LanguageDep, paid: PaidDep
) -> Understanding:
    k = store.knowledge()
    _require([body.variant_id], k.variants, "variant")
    return language.understand(body.text, k, body.variant_id, paid=paid)


class DiagnoseIn(Observations):
    lang: Lang = "en"


class ReasonOut(BaseModel):
    kind: Literal["symptom", "dtc", "check"]
    id: str
    label: str
    supports: bool


class CandidateOut(BaseModel):
    fault_id: str
    name: str
    system: str
    component: str
    severity: Severity
    hv: bool
    probability: float
    reasons: list[ReasonOut]


class CheckOut(BaseModel):
    id: str
    ask: str
    ask_en: str
    how: str
    how_en: str
    minutes: int


class NoticeOut(BaseModel):
    id: str
    fault_id: str
    message: str
    created_at: datetime


class SignOut(Sign):
    label: str


class DiagnoseOut(BaseModel):
    status: Literal["need_symptom", "ask", "diagnosed", "handover"]
    candidates: list[CandidateOut]
    unknown_probability: float
    next_check: CheckOut | None
    notices: list[NoticeOut] = []
    also_check: list[SignOut] = []
    """Signs of danger that the found fault does not explain."""


def _describe(k: Knowledge, language: Language, d: Diagnosis, lang: str) -> DiagnoseOut:
    def label(kind: str, key: str):
        if kind == "symptom":
            return k.symptoms[key].name
        if kind == "dtc":
            return f"{key} {k.dtcs[key].name}"
        return k.checks[key].ask

    wanted = {("fault", c.fault_id): k.faults[c.fault_id].name for c in d.candidates}
    wanted |= {(r.kind, r.id): label(r.kind, r.id) for c in d.candidates for r in c.reasons}
    if d.next_check:
        check = k.checks[d.next_check]
        wanted |= {("ask", check.id): check.ask, ("how", check.id): check.how}
    text = dict(zip(wanted, language.localise(list(wanted.values()), lang), strict=True))

    return DiagnoseOut(
        status=d.status,
        unknown_probability=d.unknown_probability,
        candidates=[
            CandidateOut(
                fault_id=c.fault_id,
                name=text["fault", c.fault_id],
                system=k.faults[c.fault_id].system,
                component=k.faults[c.fault_id].component,
                severity=k.faults[c.fault_id].severity,
                hv=k.faults[c.fault_id].hv,
                probability=c.probability,
                reasons=[ReasonOut(**r.model_dump(), label=text[r.kind, r.id]) for r in c.reasons],
            )
            for c in d.candidates
        ],
        also_check=[SignOut(**s.model_dump(), label=text[s.kind, s.id]) for s in d.also_check],
        next_check=CheckOut(
            id=check.id,
            ask=text["ask", check.id],
            ask_en=check.ask["en"],
            how=text["how", check.id],
            how_en=check.how,
            minutes=check.minutes,
        )
        if d.next_check
        else None,
    )


@app.post("/diagnose")
def diagnose(body: DiagnoseIn, store: StoreDep, language: LanguageDep) -> DiagnoseOut:
    k = store.knowledge()
    _check_observations(k, body)
    d = Engine(k, store.evidence()).diagnose(body)
    out = _describe(k, language, d, body.lang)
    likely = {c.fault_id: c.probability for c in d.candidates}
    found = notices.relevant(store.notices(), body.variant_id, likely)
    texts = language.localise([n.message for n in found], body.lang)
    out.notices = [
        NoticeOut(id=n.id, fault_id=n.fault_id, message=text, created_at=n.created_at)
        for n, text in zip(found, texts, strict=True)
    ]
    return out


# --- repair ------------------------------------------------------------------


class RepairIn(BaseModel):
    variant_id: str
    fault_id: str
    lang: Lang = "en"
    confirmed: list[str] = Field(default_factory=list, max_length=20)


class SafetyOut(BaseModel):
    id: str
    text: str
    text_en: str


class StepOut(BaseModel):
    text: str
    text_en: str


class PartOut(BaseModel):
    id: str
    name: str
    price: int
    reman_price: int | None


class RepairOut(BaseModel):
    locked: bool
    safety: list[SafetyOut]
    minutes: int | None = None
    tools: list[str] = []
    steps: list[StepOut] = []
    parts: list[PartOut] = []


@app.post("/repair")
def repair(body: RepairIn, store: StoreDep, language: LanguageDep) -> RepairOut:
    """Repair steps. High voltage steps stay locked until every safety item is confirmed."""
    k = store.knowledge()
    fault = _fault_of_variant(k, body.variant_id, body.fault_id)
    safety = []
    if fault.hv:
        texts = language.localise([s.text for s in k.safety.values()], body.lang)
        safety = [
            SafetyOut(id=s.id, text=t, text_en=s.text["en"])
            for s, t in zip(k.safety.values(), texts, strict=True)
        ]
        if not k.safety.keys() <= set(body.confirmed):
            return RepairOut(locked=True, safety=safety)

    steps = fault.repair.steps
    return RepairOut(
        locked=False,
        safety=safety,
        minutes=fault.repair.minutes,
        tools=fault.repair.tools,
        steps=[
            StepOut(text=t, text_en=s)
            for s, t in zip(steps, language.localise(list(steps), body.lang), strict=True)
        ],
        parts=[PartOut(**k.parts[p].model_dump()) for p in fault.repair.parts],
    )


# --- workshop sign-in --------------------------------------------------------


def _token(auth: Auth, account: str, code: str, client: str) -> str:
    try:
        token = auth.sign_in(account, code, client)
    except TooManyAttempts as error:
        raise HTTPException(429, "too many wrong codes, wait a minute") from error
    if token is None:
        raise HTTPException(401, "the code is wrong")
    return token


class SignInIn(BaseModel):
    workshop_id: str
    code: str = Field(min_length=1, max_length=64)


class SignInOut(BaseModel):
    token: str
    workshop_id: str
    seconds: int


@app.post("/workshop/sign-in")
def sign_in(body: SignInIn, store: StoreDep, auth: AuthDep, client: ClientDep) -> SignInOut:
    _require([body.workshop_id], store.knowledge().workshops, "workshop")
    token = _token(auth, body.workshop_id, body.code, client)
    return SignInOut(token=token, workshop_id=body.workshop_id, seconds=TOKEN_SECONDS)


class BrandSignInIn(BaseModel):
    code: str = Field(min_length=1, max_length=64)


class BrandSignInOut(BaseModel):
    token: str
    seconds: int


@app.post("/brand/sign-in")
def brand_sign_in(body: BrandSignInIn, auth: AuthDep, client: ClientDep) -> BrandSignInOut:
    return BrandSignInOut(token=_token(auth, BRAND, body.code, client), seconds=TOKEN_SECONDS)


@app.get("/brand/me", dependencies=[Depends(signed_in_brand)])
def brand_me() -> dict:
    return {"brand": True}


@app.get("/workshop/me")
def me(workshop: WorkshopDep) -> dict:
    return {"workshop_id": workshop}


# --- closing a job -----------------------------------------------------------


class CaseIn(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    """Made by the phone, so that a job sent twice after a bad connection counts once."""
    closed_at: AwareDatetime | None = None
    """Set for jobs that were closed without a network."""
    variant_id: str
    symptoms: list[str] = Field(default_factory=list, max_length=40)
    dtcs: list[str] = Field(default_factory=list, max_length=40)
    fault_id: str | None = None
    outcome: Outcome
    minutes: int = Field(ge=0, le=10_000)
    odometer_km: int | None = Field(default=None, ge=0, le=2_000_000)
    passport_id: str | None = Field(default=None, max_length=64)
    """The car's passport. Without one the job starts a new passport."""
    mechanic_id: str | None = Field(default=None, max_length=64)


class CaseOut(BaseModel):
    id: str
    passport_id: str
    fixed_before: int
    """Confirmed repairs of this fault on this variant, this job included."""


@app.post("/cases", status_code=201, dependencies=[at_most(120, "cases")])
def close_case(body: CaseIn, store: StoreDep, workshop: WorkshopDep) -> CaseOut:
    k = store.knowledge()
    _require([body.variant_id], k.variants, "variant")
    _require(body.symptoms, k.symptoms, "symptom")
    _require(body.dtcs, k.dtcs, "fault code")
    if body.fault_id:
        _fault_of_variant(k, body.variant_id, body.fault_id)
    elif body.outcome != "handover":
        raise HTTPException(422, "fault_id is needed unless the job goes to the hotline")

    def saved(case: Case) -> CaseOut:
        by_fault = store.evidence().variant_fault.get(case.variant_id, {})
        return CaseOut(
            id=case.id,
            passport_id=case.passport_id or "",
            fixed_before=by_fault.get(case.fault_id or "", 0),
        )

    if (known := store.case(str(body.id))) is not None:
        if known.workshop_id != workshop:
            raise HTTPException(409, "another workshop has already used this job id")
        return saved(known)

    now = datetime.now(UTC)
    closed_at = min(body.closed_at or now, now)
    if now - closed_at > timedelta(days=MAX_OFFLINE_DAYS):
        raise HTTPException(422, "this job is too old to be added")
    if body.passport_id:
        passport = store.passport(body.passport_id)
        if passport is None:
            raise HTTPException(404, "this service passport does not exist")
        if passport.variant_id != body.variant_id:
            raise HTTPException(422, "this service passport belongs to another car")
    else:
        passport = Passport(id=token_urlsafe(16), variant_id=body.variant_id, created_at=now)
        store.add_passport(passport)
    # A job must not get lost because a person has left or has deleted the record since.
    people = {m.id for m in store.mechanics(workshop)} if body.mechanic_id else set()
    case = Case(
        id=str(body.id),
        workshop_id=workshop,
        closed_at=closed_at,
        source="live",
        **body.model_dump(exclude={"id", "closed_at", "passport_id", "mechanic_id"}),
        passport_id=passport.id,
        mechanic_id=body.mechanic_id if body.mechanic_id in people else None,
    )
    store.add_cases([case])
    return saved(case)


# --- recalls -----------------------------------------------------------------


class RecallOut(BaseModel):
    id: str
    fault: str
    message: str
    severity: Severity
    built_from: str | None
    built_to: str | None
    high_voltage: bool
    parts: list[str]
    created_at: datetime


def _recalls_out(
    k: Knowledge, language: Language, found: list[Recall], lang: str
) -> list[RecallOut]:
    faults = [k.faults[r.fault_id] for r in found]
    texts = language.localise([*(f.name for f in faults), *(r.message for r in found)], lang)
    return [
        RecallOut(
            **r.model_dump(include={"id", "severity", "built_from", "built_to", "created_at"}),
            fault=texts[i],
            message=texts[len(found) + i],
            high_voltage=f.hv,
            parts=parts_of(k, f),
        )
        for i, (r, f) in enumerate(zip(found, faults, strict=True))
    ]


def _open_recalls(store: Store, variant_id: str, passport_id: str | None) -> list[Recall]:
    results = store.recall_results([passport_id]) if passport_id else []
    return recalls.still_open(store.recalls(), results, variant_id, passport_id)


class OpenRecallsIn(BaseModel):
    """The links are secrets, so they come in the body and not in the address."""

    variant_id: str
    passport_id: str | None = Field(default=None, max_length=64)
    fleet_key: str | None = Field(default=None, max_length=64)
    lang: Lang = "en"


@app.post("/recalls/open")
def open_recalls(body: OpenRecallsIn, store: StoreDep, language: LanguageDep) -> list[RecallOut]:
    """Recalls that are not done on this car. Without a passport: all for this model."""
    k = store.knowledge()
    _require([body.variant_id], k.variants, "variant")
    passport_id = body.passport_id
    if passport_id is None and body.fleet_key:
        car = store.fleet_car(key=body.fleet_key)
        if car and car.variant_id == body.variant_id:
            passport_id = car.passport_id
    return _recalls_out(k, language, _open_recalls(store, body.variant_id, passport_id), body.lang)


class RecallResultIn(BaseModel):
    result: Literal["done", "not_affected"]
    passport_id: str | None = Field(default=None, max_length=64)
    """The car's passport. Without one the recall starts a new passport."""


@app.post("/workshop/recalls/{recall_id}/result", status_code=201)
def settle_recall(
    recall_id: str, body: RecallResultIn, store: StoreDep, workshop: WorkshopDep
) -> dict:
    recall = next((r for r in store.recalls() if r.id == recall_id and r.ended_at is None), None)
    if recall is None:
        raise HTTPException(404, "there is no open recall with this id")
    if body.result == "not_affected" and not (recall.built_from or recall.built_to):
        raise HTTPException(422, "this recall is for every car of this model")
    now = datetime.now(UTC)
    if body.passport_id:
        passport = store.passport(body.passport_id)
        if passport is None:
            raise HTTPException(404, "this service passport does not exist")
        if passport.variant_id != recall.variant_id:
            raise HTTPException(422, "this recall is for another car")
    else:
        passport = Passport(id=token_urlsafe(16), variant_id=recall.variant_id, created_at=now)
        store.add_passport(passport)
    store.set_recall_result(
        RecallResult(
            recall_id=recall.id,
            passport_id=passport.id,
            workshop_id=workshop,
            result=body.result,
            at=now,
        )
    )
    return {"passport_id": passport.id}


# --- service passport --------------------------------------------------------


class JobOut(BaseModel):
    id: str
    date: datetime
    workshop: str
    region: str
    outcome: Outcome
    fault: str | None
    component: str | None
    parts: list[str]
    """Parts that this repair normally needs."""
    odometer_km: int | None


class RecallDoneOut(BaseModel):
    id: str
    fault: str
    result: Literal["done", "not_affected"]
    workshop: str
    date: datetime


class PassportOut(BaseModel):
    id: str
    variant_id: str
    car: str
    created_at: datetime
    status: Literal["empty", "clear", "check"]
    confirmed_repairs: int
    open_faults: list[str]
    unexplained: int
    open_signs: list[str]
    """Signs of danger that no confirmed repair explains."""
    odometer_drops: list[OdometerDrop]
    jobs: list[JobOut]
    """Newest first."""
    recalls: list[RecallOut]
    """Not done yet."""
    recalls_done: list[RecallDoneOut]


@app.get("/passports/{passport_id}")
def get_passport(
    passport_id: str, store: StoreDep, language: LanguageDep, lang: Lang = "en"
) -> PassportOut:
    """Anyone with the link can read it. It holds no name, number plate or exact place."""
    k = store.knowledge()
    passport = store.passport(passport_id)
    if passport is None:
        raise HTTPException(404, "this service passport does not exist")
    cases = store.passport_cases(passport_id)
    result = review(k, cases)
    ids = list(dict.fromkeys(c.fault_id for c in cases if c.fault_id))
    names = dict(zip(ids, language.localise([k.faults[f].name for f in ids], lang), strict=True))

    all_recalls, results = store.recalls(), store.recall_results([passport_id])
    waiting = recalls.still_open(all_recalls, results, passport.variant_id, passport_id)
    fault_of = {r.id: k.faults[r.fault_id].name for r in all_recalls}
    settled = language.localise([fault_of[r.recall_id] for r in results], lang)

    def job(c: Case) -> JobOut:
        workshop = k.workshops[c.workshop_id]
        fault = k.faults[c.fault_id] if c.fault_id else None
        return JobOut(
            id=c.id,
            date=c.closed_at,
            workshop=workshop.name,
            region=k.regions[workshop.region].name,
            outcome=c.outcome,
            fault=names[fault.id] if fault else None,
            component=fault.component if fault else None,
            parts=parts_of(k, fault) if fault and c.outcome == "fixed" else [],
            odometer_km=c.odometer_km,
        )

    return PassportOut(
        id=passport.id,
        variant_id=passport.variant_id,
        car=k.variants[passport.variant_id].name,
        created_at=passport.created_at,
        status="check" if waiting else result.status,
        confirmed_repairs=result.confirmed_repairs,
        open_faults=[names[f] for f in result.open_faults],
        unexplained=result.unexplained,
        open_signs=language.localise(
            [
                k.symptoms[s.id].name if s.kind == "symptom" else f"{s.id} {k.dtcs[s.id].name}"
                for s in result.open_signs
            ],
            lang,
        ),
        odometer_drops=result.odometer_drops,
        jobs=[job(c) for c in reversed(cases)],
        recalls=_recalls_out(k, language, waiting, lang),
        recalls_done=[
            RecallDoneOut(
                id=r.recall_id,
                fault=name,
                result=r.result,
                workshop=k.workshops[r.workshop_id].name,
                date=r.at,
            )
            for r, name in zip(results, settled, strict=True)
        ],
    )


# --- mechanics and their skill record -----------------------------------------


class MechanicIn(BaseModel):
    """A new person with a name, or a person who already has a record, with its link."""

    name: str = Field(default="", max_length=40)
    link: str = Field(default="", max_length=64)


class MechanicOut(BaseModel):
    id: str
    name: str


class NewMechanicOut(MechanicOut):
    link: str | None
    """Only given once, when the record is made. It belongs to the mechanic."""


@app.get("/workshop/mechanics")
def list_mechanics(workshop: WorkshopDep, store: StoreDep) -> list[MechanicOut]:
    """Names only. What a person has done is in the record, which the workshop cannot open."""
    return [MechanicOut(id=m.id, name=m.name) for m in store.mechanics(workshop)]


@app.post("/workshop/mechanics", status_code=201)
def add_mechanic(body: MechanicIn, workshop: WorkshopDep, store: StoreDep) -> NewMechanicOut:
    if body.link:
        known = store.mechanic(link=body.link)
        if known is None:
            raise HTTPException(404, "this skill record does not exist")
        store.set_member(known.id, workshop, True)
        return NewMechanicOut(id=known.id, name=known.name, link=None)
    name = " ".join(body.name.split())
    if not name:
        raise HTTPException(422, "a name is needed")
    if len(store.mechanics(workshop)) >= MAX_MECHANICS:
        raise HTTPException(422, "this workshop has too many mechanics")
    mechanic = Mechanic(
        id=str(uuid4()),
        link=token_urlsafe(16),
        name=name,
        workshops=[workshop],
        created_at=datetime.now(UTC),
    )
    store.add_mechanic(mechanic)
    return NewMechanicOut(id=mechanic.id, name=name, link=mechanic.link)


@app.post("/workshop/mechanics/{mechanic_id}/remove")
def remove_mechanic(mechanic_id: str, workshop: WorkshopDep, store: StoreDep) -> dict:
    """The person leaves this workshop. The record stays with the person."""
    if mechanic_id not in {m.id for m in store.mechanics(workshop)}:
        raise HTTPException(404, "this person does not work here")
    store.set_member(mechanic_id, workshop, False)
    return {"id": mechanic_id}


class FaultName(BaseModel):
    id: str
    name: str


class SystemOut(BaseModel):
    system: str
    fixed: int
    done: list[FaultName]
    open: list[FaultName]


class SkillsOut(BaseModel):
    name: str
    jobs: int
    fixed: int
    high_voltage_fixed: int
    since: datetime | None
    workshops: list[str]
    systems: list[SystemOut]


def _record(link: str, store: Store) -> Mechanic:
    mechanic = store.mechanic(link=link)
    if mechanic is None:
        raise HTTPException(404, "this skill record does not exist")
    return mechanic


@app.get("/skills/{link}")
def get_skills(link: str, store: StoreDep, language: LanguageDep, lang: Lang = "en") -> SkillsOut:
    k, mechanic = store.knowledge(), _record(link, store)
    r = skills.review(k, store.mechanic_cases(mechanic.id))
    ids = [f for s in r.systems for f in [*s.done, *s.open]]
    names = dict(zip(ids, language.localise([k.faults[f].name for f in ids], lang), strict=True))

    def named(faults: list[str]) -> list[FaultName]:
        return [FaultName(id=f, name=names[f]) for f in faults]

    return SkillsOut(
        name=mechanic.name,
        jobs=r.jobs,
        fixed=r.fixed,
        high_voltage_fixed=r.high_voltage_fixed,
        since=r.since,
        workshops=[k.workshops[w].name for w in r.workshops],
        systems=[
            SystemOut(system=s.system, fixed=s.fixed, done=named(s.done), open=named(s.open))
            for s in r.systems
        ],
    )


@app.post("/skills/{link}/forget")
def forget(link: str, store: StoreDep) -> dict:
    """Delete the person. The jobs stay in the graph, without a name."""
    store.forget_mechanic(_record(link, store).id)
    return {"forgotten": True}


# --- owner helpline ----------------------------------------------------------


class TriageIn(BaseModel):
    text: str = Field(default="", max_length=2000)
    symptoms: list[str] = Field(default_factory=list, max_length=40)
    """Picked by hand, for example a warning light."""
    variant_id: str
    lang: Lang = "en"


class CauseOut(BaseModel):
    fault_id: str
    name: str
    explanation: str


class TriageOut(BaseModel):
    understood: bool
    symptoms: list[str]
    dtcs: list[str]
    urgency: Severity | None = None
    high_voltage: bool = False
    causes: list[CauseOut] = []
    cost_low: int | None = None
    cost_high: int | None = None


def repair_cost(k: Knowledge, fault: Fault) -> tuple[int, int]:
    labour = fault.repair.minutes / 60 * LABOUR_PER_HOUR
    parts = [k.parts[p] for p in fault.repair.parts]
    low = labour + sum(p.reman_price or p.price for p in parts)
    high = labour + sum(p.price for p in parts)
    return round(low / 100) * 100, round(high / 100) * 100


@app.post("/triage")
def triage(body: TriageIn, store: StoreDep, language: LanguageDep, paid: PaidDep) -> TriageOut:
    k = store.knowledge()
    _require([body.variant_id], k.variants, "variant")
    _require(body.symptoms, k.symptoms, "symptom")
    symptoms, dtcs = list(dict.fromkeys(body.symptoms)), []
    if body.text.strip():
        heard = language.understand(body.text, k, body.variant_id, paid=paid)
        symptoms = list(dict.fromkeys(symptoms + heard.symptoms))
        dtcs = heard.dtcs
    if not symptoms and not dtcs:
        return TriageOut(understood=False, symptoms=[], dtcs=[])

    urgency, faults = judge(
        Engine(k, store.evidence()),
        Observations(variant_id=body.variant_id, symptoms=symptoms, dtcs=dtcs),
    )
    texts = language.localise([f.name for f in faults] + [f.owner for f in faults], body.lang)
    costs = [repair_cost(k, f) for f in faults]
    return TriageOut(
        understood=True,
        symptoms=symptoms,
        dtcs=dtcs,
        urgency=urgency,
        high_voltage=any(f.hv for f in faults),
        causes=[
            CauseOut(fault_id=f.id, name=texts[i], explanation=texts[len(faults) + i])
            for i, f in enumerate(faults)
        ],
        cost_low=min((c[0] for c in costs), default=None),
        cost_high=max((c[1] for c in costs), default=None),
    )


# --- in the car --------------------------------------------------------------


class AssessIn(BaseModel):
    variant_id: str
    samples: list[Sample] = Field(default_factory=list, max_length=600)
    dtcs: list[str] = Field(default_factory=list, max_length=60)
    symptoms: list[str] = Field(default_factory=list, max_length=40)
    """What the driver said, already matched to symptoms."""
    trip: list[str] = Field(default_factory=list, max_length=40)
    """Rules that matched earlier in this trip. Low boost, for example, cannot show at a stop."""
    fleet_key: str | None = Field(default=None, max_length=64)
    """Set if the car belongs to a fleet. The fleet then sees the problems of the car."""
    lang: Lang = "en"


class AlertOut(BaseModel):
    severity: Severity
    title: str
    action: str
    high_voltage: bool


class AssessOut(BaseModel):
    moving: bool
    alert: AlertOut | None
    findings: list[str]
    causes: list[CauseOut]
    symptoms: list[str]
    dtcs: list[str]
    answers: list[Answer]
    """Checks the car has answered, so that the mechanic does not have to."""
    trip: list[str]
    """Send this back with the next request."""
    unknown_dtcs: list[str]
    in_fleet: bool = False
    """The fleet has received the state of this car."""


@app.post("/vehicle/assess")
def assess(body: AssessIn, store: StoreDep, language: LanguageDep) -> AssessOut:
    """Judge the last seconds of car data. While the car moves, the reply holds no detail."""
    k, book = store.knowledge(), load_book()
    _require([body.variant_id], k.variants, "variant")
    _require(body.symptoms, k.symptoms, "symptom")
    car = evaluate(book, k, body.variant_id, body.samples, body.trip)
    codes = list(dict.fromkeys(c.upper() for c in body.dtcs))
    dtcs = [c for c in codes if c in k.dtcs]
    unknown = [c for c in codes if c not in k.dtcs]
    symptoms = list(dict.fromkeys(car.symptoms + body.symptoms))
    result = AssessOut(
        moving=car.moving,
        alert=None,
        findings=[],
        causes=[],
        symptoms=symptoms,
        dtcs=dtcs,
        answers=car.answers,
        unknown_dtcs=unknown,
        trip=car.matched,
        in_fleet=body.fleet_key is not None
        and _tell_fleet(store, body, symptoms, dtcs, unknown, car.answers),
    )
    if not (car.problems or codes or body.symptoms):
        return result

    severity, faults = judge(
        Engine(k, store.evidence()),
        Observations(variant_id=body.variant_id, symptoms=symptoms, dtcs=dtcs, answers=car.answers),
    )
    if unknown and severity == "plan":
        severity = "soon"  # nobody knows yet what this code means
    seen = [r.text for r in car.problems] + [k.symptoms[s].name for s in body.symptoms]
    seen += [f"{c} {k.dtcs[c].name}" for c in dtcs] + unknown
    title = seen[0] if car.problems or body.symptoms else book.code_stored
    action = book.actions[severity]
    if severity == "soon" and car.problems and car.problems[0].action:
        action = car.problems[0].action
    texts = language.localise([title, action, *seen], body.lang)
    result.alert = AlertOut(
        severity=severity,
        title=texts[0],
        action=texts[1],
        high_voltage=any(f.hv for f in faults),
    )
    if car.moving:
        return result
    result.findings = texts[2:]
    about = language.localise([f.name for f in faults] + [f.owner for f in faults], body.lang)
    result.causes = [
        CauseOut(fault_id=f.id, name=about[i], explanation=about[len(faults) + i])
        for i, f in enumerate(faults)
    ]
    return result


# --- cars on the way to a workshop -------------------------------------------


class BookingIn(BaseModel):
    workshop_id: str
    variant_id: str
    symptoms: list[str] = Field(default_factory=list, max_length=40)
    dtcs: list[str] = Field(default_factory=list, max_length=40)
    answers: list[Answer] = Field(default_factory=list, max_length=40)
    passport_id: str | None = Field(default=None, max_length=64)
    recall_id: str | None = Field(default=None, max_length=64)
    fleet_key: str | None = Field(default=None, max_length=64)
    """Set by the screen in a fleet car, so that the repair lands in its own passport."""


class BookingOut(BaseModel):
    """What the owner sees."""

    id: str
    code: str
    workshop: str
    car: str
    status: BookingStatus
    created_at: datetime


class ExpectedFault(BaseModel):
    name: str
    probability: float
    parts: list[str]


class IncomingRecall(BaseModel):
    fault: str
    message: str
    parts: list[str]


class IncomingOut(BookingOut):
    """What the workshop sees."""

    variant_id: str
    symptoms: list[str]
    dtcs: list[str]
    answers: list[Answer]
    passport_id: str | None
    high_voltage: bool
    expected: list[ExpectedFault]
    recall: IncomingRecall | None = None


def _booking_out(k: Knowledge, b: Booking) -> dict:
    return {
        "id": b.id,
        "code": b.code,
        "workshop": k.workshops[b.workshop_id].name,
        "car": k.variants[b.variant_id].name,
        "status": b.status,
        "created_at": b.created_at,
    }


def _since() -> datetime:
    return datetime.now(UTC) - timedelta(days=BOOKING_DAYS)


@app.post("/bookings", status_code=201, dependencies=[at_most(20, "bookings")])
def book(body: BookingIn, store: StoreDep) -> BookingOut:
    """Tell a workshop that a car is coming. No name or phone number is asked."""
    k = store.knowledge()
    _require([body.workshop_id], k.workshops, "workshop")
    _check_observations(
        k,
        Observations(
            variant_id=body.variant_id,
            symptoms=body.symptoms,
            dtcs=body.dtcs,
            answers=body.answers,
        ),
    )
    checks = {a.check_id: a.result for a in body.answers if a.result != "skip"}
    car = store.fleet_car(key=body.fleet_key) if body.fleet_key else None
    if car and car.variant_id == body.variant_id:
        body.passport_id = car.passport_id
    else:
        car = None
    if body.recall_id:
        waiting = _open_recalls(store, body.variant_id, body.passport_id)
        if body.recall_id not in [r.id for r in waiting]:
            raise HTTPException(422, "this recall is not open for this car")
    elif not body.symptoms and not body.dtcs and "yes" not in checks.values():
        raise HTTPException(422, "say what is wrong with the car first")
    if body.passport_id and store.passport(body.passport_id) is None:
        raise HTTPException(404, "this service passport does not exist")
    details = body.model_dump(exclude={"answers", "fleet_key"})
    booking = _make_booking(store, checks=checks, **details)
    if car:
        store.save_fleet_car(car.model_copy(update={"booking_id": booking.id}))
    return BookingOut(**_booking_out(k, booking))


def _make_booking(store: Store, *, workshop_id: str, **car) -> Booking:
    waiting = store.open_bookings(workshop_id, _since())
    if len(waiting) >= MAX_OPEN_BOOKINGS:
        raise HTTPException(429, "this workshop has too many cars on the way")

    used = {b.code for b in waiting}
    while (code := "".join(choice(CODE_LETTERS) for _ in range(4))) in used:
        pass
    booking = Booking(
        id=token_urlsafe(16),
        code=code,
        workshop_id=workshop_id,
        created_at=datetime.now(UTC),
        **car,
    )
    store.add_booking(booking)
    return booking


@app.get("/bookings/{booking_id}")
def get_booking(booking_id: str, store: StoreDep) -> BookingOut:
    booking = store.booking(booking_id)
    if booking is None:
        raise HTTPException(404, "this booking does not exist")
    return BookingOut(**_booking_out(store.knowledge(), booking))


@app.get("/workshop/bookings")
def incoming(
    workshop: WorkshopDep, store: StoreDep, language: LanguageDep, lang: Lang = "en"
) -> list[IncomingOut]:
    """Cars on the way, with the parts they will probably need."""
    k, evidence = store.knowledge(), store.evidence()
    known = {r.id: r for r in store.recalls()}
    out = []
    for b in store.open_bookings(workshop, _since()):
        answers = [Answer(check_id=c, result=r, by_car=True) for c, r in b.checks.items()]
        obs = Observations(
            variant_id=b.variant_id, symptoms=b.symptoms, dtcs=b.dtcs, answers=answers
        )
        signs = b.symptoms or b.dtcs or "yes" in b.checks.values()
        found = Engine(k, evidence).diagnose(obs).candidates if signs else []
        likely = [c for c in found if c.probability >= LIKELY_CAUSE][:2] or found[:1]
        recall = [known[b.recall_id]] if b.recall_id in known else []
        faults = [k.faults[c.fault_id] for c in likely]
        names = language.localise([f.name for f in faults], lang)
        out.append(
            IncomingOut(
                **_booking_out(k, b),
                variant_id=b.variant_id,
                symptoms=b.symptoms,
                dtcs=b.dtcs,
                answers=answers,
                passport_id=b.passport_id,
                high_voltage=any(f.hv for f in [*faults, *(k.faults[r.fault_id] for r in recall)]),
                recall=next(
                    (
                        IncomingRecall(fault=r.fault, message=r.message, parts=r.parts)
                        for r in _recalls_out(k, language, recall, lang)
                    ),
                    None,
                ),
                expected=[
                    ExpectedFault(name=n, probability=c.probability, parts=parts_of(k, f))
                    for n, c, f in zip(names, likely, faults, strict=True)
                ],
            )
        )
    return out


class BookingUpdate(BaseModel):
    status: BookingStatus


@app.post("/workshop/bookings/{booking_id}")
def update_booking(
    booking_id: str, body: BookingUpdate, workshop: WorkshopDep, store: StoreDep
) -> BookingOut:
    booking = store.booking(booking_id)
    if booking is None or booking.workshop_id != workshop:
        raise HTTPException(404, "this booking does not exist")
    store.set_booking_status(booking_id, body.status)
    changed = booking.model_copy(update={"status": body.status})
    return BookingOut(**_booking_out(store.knowledge(), changed))


# --- fleets ------------------------------------------------------------------


def _open_problems(store: Store, car: FleetCar) -> FleetCar:
    """The car without problems that a workshop has repaired since."""
    if car.since is None:
        return car
    return fleet.after_repairs(store.knowledge(), car, store.passport_cases(car.passport_id))


def _tell_fleet(
    store: Store,
    body: AssessIn,
    symptoms: list[str],
    dtcs: list[str],
    unknown: list[str],
    answers: list[Answer],
) -> bool:
    car = store.fleet_car(key=body.fleet_key)
    if car is None or car.variant_id != body.variant_id:
        return False
    now, before = datetime.now(UTC), _open_problems(store, car)
    after = fleet.report(before, symptoms, dtcs, unknown, answers, now)
    if before is not car or fleet.worth_writing(car, after):
        store.save_fleet_car(after)
    return True


class FleetIn(BaseModel):
    name: str = Field(default="", max_length=60)
    example: bool = False
    """Fill the board with made-up cars."""


class FleetMade(BaseModel):
    id: str


class FleetCarIn(BaseModel):
    label: str = Field(min_length=1, max_length=30)
    variant_id: str


class FleetCarMade(BaseModel):
    id: str
    label: str
    key: str
    """Given once. The car needs it to report."""


class FleetCarOut(BaseModel):
    id: str
    label: str
    variant_id: str
    car: str
    passport_id: str
    status: fleet.Status
    since: datetime | None
    seen_at: datetime | None
    high_voltage: bool = False
    signs: list[str] = []
    causes: list[CauseOut] = []
    cost_low: int | None = None
    cost_high: int | None = None
    booking: BookingOut | None = None
    recalls: list[RecallOut] = []


class FleetOut(BaseModel):
    id: str
    name: str
    example: bool
    cars: list[FleetCarOut]
    """What needs a person first."""


def _fleet(fleet_id: str, store: Store) -> Fleet:
    found = store.fleet(fleet_id)
    if found is None:
        raise HTTPException(404, "this fleet does not exist")
    return found


def _car_of_fleet(fleet_id: str, car_id: str, store: Store) -> FleetCar:
    _fleet(fleet_id, store)
    for car in store.fleet_cars(fleet_id):
        if car.id == car_id:
            return car
    raise HTTPException(404, "this car is not in the fleet")


def _add_fleet_car(store: Store, owner: Fleet, label: str, variant_id: str, **state) -> FleetCar:
    """Every fleet car has a service passport, so a confirmed repair clears the board."""
    passport = Passport(
        id=token_urlsafe(16),
        variant_id=variant_id,
        created_at=datetime.now(UTC),
        example=owner.example,
    )
    store.add_passport(passport)
    car = FleetCar(
        id=str(uuid4()),
        key=token_urlsafe(16),
        fleet_id=owner.id,
        label=label,
        variant_id=variant_id,
        passport_id=passport.id,
        **state,
    )
    store.add_fleet_car(car)
    return car


@app.post("/fleets", status_code=201, dependencies=[at_most(10, "fleets")])
def make_fleet(body: FleetIn, store: StoreDep) -> FleetMade:
    name = body.name.strip()
    if not name:
        raise HTTPException(422, "the fleet needs a name")
    now = datetime.now(UTC)
    made = Fleet(id=token_urlsafe(16), name=name, example=body.example, created_at=now)
    store.add_fleet(made)
    for e in fleet.EXAMPLES if body.example else []:
        seen = now - timedelta(minutes=e["minutes"])
        state = {key: e[key] for key in ("symptoms", "dtcs", "checks") if key in e}
        problem = "symptoms" in state or "dtcs" in state
        _add_fleet_car(
            store,
            made,
            e["label"],
            e["variant_id"],
            seen_at=seen,
            since=seen if problem else None,
            **state,
        )
    return FleetMade(id=made.id)


@app.get("/fleets/{fleet_id}")
def get_fleet(fleet_id: str, store: StoreDep, language: LanguageDep, lang: Lang = "en") -> FleetOut:
    k, found, now = store.knowledge(), _fleet(fleet_id, store), datetime.now(UTC)
    engine = Engine(k, store.evidence())
    in_fleet, all_recalls = store.fleet_cars(fleet_id), store.recalls()
    results = store.recall_results([c.passport_id for c in in_fleet])

    def describe(car: FleetCar) -> FleetCarOut:
        car = _open_problems(store, car)
        out = FleetCarOut(
            **car.model_dump(include={"id", "label", "variant_id", "passport_id"}),
            car=k.variants[car.variant_id].name,
            status=fleet.status_without_problem(car, now),
            since=car.since,
            seen_at=car.seen_at,
        )
        waiting = recalls.still_open(all_recalls, results, car.variant_id, car.passport_id)
        out.recalls = _recalls_out(k, language, waiting, lang)
        out.status = recalls.worst(out.status, *(r.severity for r in waiting))
        if waiting or fleet.has_problem(car):
            booking = store.booking(car.booking_id) if car.booking_id else None
            if booking and booking.created_at >= _since():
                out.booking = BookingOut(**_booking_out(k, booking))
        if not fleet.has_problem(car):
            return out
        level, faults = judge(engine, fleet.observations(car))
        out.status = recalls.worst(level, out.status, *(["soon"] if car.other_codes else []))
        measured = [c for c, result in car.checks.items() if result == "yes"]
        signs = [k.symptoms[s].name for s in car.symptoms]
        signs += [
            r.text for c in measured for r in load_book().rules if r.check == c and r.is_problem
        ]
        texts = language.localise(
            [*signs, *(f.name for f in faults), *(f.owner for f in faults)], lang
        )
        names = texts[len(signs) :]
        out.signs = texts[: len(signs)]
        out.signs += [f"{c} {k.dtcs[c].name}" for c in car.dtcs] + car.other_codes
        out.high_voltage = any(f.hv for f in faults)
        out.causes = [
            CauseOut(fault_id=f.id, name=names[i], explanation=names[len(faults) + i])
            for i, f in enumerate(faults)
        ]
        costs = [repair_cost(k, f) for f in faults]
        out.cost_low = min((c[0] for c in costs), default=None)
        out.cost_high = max((c[1] for c in costs), default=None)
        return out

    cars = [describe(c) for c in in_fleet]
    cars.sort(key=lambda c: fleet.ORDER.index(c.status))
    return FleetOut(id=found.id, name=found.name, example=found.example, cars=cars)


@app.post("/fleets/{fleet_id}/cars", status_code=201)
def add_car(fleet_id: str, body: FleetCarIn, store: StoreDep) -> FleetCarMade:
    owner = _fleet(fleet_id, store)
    _require([body.variant_id], store.knowledge().variants, "variant")
    label, cars = body.label.strip(), store.fleet_cars(fleet_id)
    if not label:
        raise HTTPException(422, "the car needs a name")
    if any(c.label.casefold() == label.casefold() for c in cars):
        raise HTTPException(409, "there is already a car with this name")
    if len(cars) >= MAX_FLEET_CARS:
        raise HTTPException(429, "this fleet has too many cars")
    car = _add_fleet_car(store, owner, label, body.variant_id)
    return FleetCarMade(id=car.id, label=car.label, key=car.key)


@app.post("/fleets/{fleet_id}/cars/{car_id}/remove")
def remove_car(fleet_id: str, car_id: str, store: StoreDep) -> dict:
    store.remove_fleet_car(_car_of_fleet(fleet_id, car_id, store).id)
    return {"removed": True}


@app.post("/fleets/{fleet_id}/cars/{car_id}/repaired")
def mark_repaired(fleet_id: str, car_id: str, store: StoreDep) -> dict:
    """For a repair outside Ustaad. If the problem is still there, the car reports it again."""
    store.save_fleet_car(fleet.cleared(_car_of_fleet(fleet_id, car_id, store)))
    return {"repaired": True}


class FleetBookingIn(BaseModel):
    workshop_id: str


@app.post("/fleets/{fleet_id}/cars/{car_id}/booking", status_code=201)
def book_fleet_car(fleet_id: str, car_id: str, body: FleetBookingIn, store: StoreDep) -> BookingOut:
    """Send the car to a workshop with everything it has measured."""
    k, car = store.knowledge(), _car_of_fleet(fleet_id, car_id, store)
    _require([body.workshop_id], k.workshops, "workshop")
    waiting = _open_recalls(store, car.variant_id, car.passport_id)
    if not (waiting or car.symptoms or car.dtcs or "yes" in car.checks.values()):
        raise HTTPException(422, "this car has no problem to send")
    old = store.booking(car.booking_id) if car.booking_id else None
    if old and old.status != "arrived" and old.created_at >= _since():
        raise HTTPException(409, "a workshop already expects this car")
    booking = _make_booking(
        store,
        workshop_id=body.workshop_id,
        recall_id=waiting[0].id if waiting else None,
        **car.model_dump(include={"variant_id", "symptoms", "dtcs", "checks", "passport_id"}),
    )
    store.save_fleet_car(car.model_copy(update={"booking_id": booking.id}))
    return BookingOut(**_booking_out(k, booking))


@app.post("/fleets/{fleet_id}/forget")
def forget_fleet(fleet_id: str, store: StoreDep) -> dict:
    """Delete the board and its cars. The service passports stay with the cars."""
    store.forget_fleet(_fleet(fleet_id, store).id)
    return {"forgotten": True}


class JoinOut(BaseModel):
    fleet: str
    label: str
    variant_id: str


@app.get("/fleet-cars/{key}")
def join(key: str, store: StoreDep) -> JoinOut:
    """Shown in the car before it starts to report, so that the driver knows who sees it."""
    car = store.fleet_car(key=key)
    if car is None:
        raise HTTPException(404, "this car is not in a fleet")
    return JoinOut(
        fleet=_fleet(car.fleet_id, store).name, label=car.label, variant_id=car.variant_id
    )


# --- manufacturer console ----------------------------------------------------


@app.get("/insights", dependencies=[Depends(brand_or_demo)])
def get_insights(store: StoreDep) -> dict:
    k = store.knowledge()
    now = datetime.now(UTC)
    cases = store.cases_since(now - timedelta(days=insights.WINDOW_DAYS))
    counts = store.recall_counts()
    return {
        "generated_at": now,
        **insights.build(k, cases, now).model_dump(),
        "notices": [
            {
                **n.model_dump(),
                "message": n.message["en"],
                "result": notices.result(n, cases).model_dump(),
            }
            for n in store.notices()
            if n.ended_at is None or n.ended_at >= now - timedelta(days=insights.RECENT_DAYS)
        ],
        "recalls": [
            {
                **r.model_dump(),
                "message": r.message["en"],
                "cars": store.count_passports(r.variant_id),
                **{n: counts.get(r.id, {}).get(n, 0) for n in ("done", "not_affected")},
            }
            for r in store.recalls()
            if r.ended_at is None or r.ended_at >= now - timedelta(days=insights.RECENT_DAYS)
        ],
        "names": {
            "variants": {v.id: v.name for v in k.variants.values()},
            "faults": {f.id: f.name["en"] for f in k.faults.values()},
            "parts": {p.id: p.name for p in k.parts.values()},
            "regions": {r.id: r.name for r in k.regions.values()},
        },
    }


NoticeText = Annotated[str, Field(min_length=5, max_length=300)]


class NoticeIn(BaseModel):
    variant_id: str
    fault_id: str
    message: dict[Lang, NoticeText]
    """By language. English is needed. Other languages are translated if they are missing."""


@app.post("/brand/notices", status_code=201, dependencies=[Depends(signed_in_brand)])
def send_notice(body: NoticeIn, store: StoreDep) -> dict:
    """Tell every mechanic who meets this fault on this car what to look at."""
    _fault_of_variant(store.knowledge(), body.variant_id, body.fault_id)
    if "en" not in body.message:
        raise HTTPException(422, "the notice needs an English text")
    same = (body.variant_id, body.fault_id)
    if any(n.ended_at is None and (n.variant_id, n.fault_id) == same for n in store.notices()):
        raise HTTPException(409, "there is already an open notice for this fault on this car")
    notice = Notice(id=str(uuid4()), created_at=datetime.now(UTC), **body.model_dump())
    store.add_notice(notice)
    return {"id": notice.id}


@app.post("/brand/notices/{notice_id}/end", dependencies=[Depends(signed_in_brand)])
def end_notice(notice_id: str, store: StoreDep) -> dict:
    if not store.end_notice(notice_id, datetime.now(UTC)):
        raise HTTPException(404, "there is no open notice with this id")
    return {"id": notice_id}


Month = Annotated[str, Field(pattern=r"^20\d\d-(0[1-9]|1[0-2])$")]


class RecallIn(BaseModel):
    variant_id: str
    fault_id: str
    severity: Severity
    message: dict[Lang, NoticeText]
    built_from: Month | None = None
    built_to: Month | None = None

    @model_validator(mode="after")
    def in_order(self) -> Self:
        if self.built_from and self.built_to and self.built_from > self.built_to:
            raise ValueError("the first month is after the last month")
        return self


@app.post("/brand/recalls", status_code=201, dependencies=[Depends(signed_in_brand)])
def start_recall(body: RecallIn, store: StoreDep) -> dict:
    """Reaches the in-car screen, fleets, service passports and workshops."""
    _fault_of_variant(store.knowledge(), body.variant_id, body.fault_id)
    if "en" not in body.message:
        raise HTTPException(422, "the recall needs an English text")
    same = (body.variant_id, body.fault_id)
    if any(r.ended_at is None and (r.variant_id, r.fault_id) == same for r in store.recalls()):
        raise HTTPException(409, "there is already an open recall for this fault on this car")
    recall = Recall(id=str(uuid4()), created_at=datetime.now(UTC), **body.model_dump())
    store.add_recall(recall)
    return {"id": recall.id}


@app.post("/brand/recalls/{recall_id}/end", dependencies=[Depends(signed_in_brand)])
def end_recall(recall_id: str, store: StoreDep) -> dict:
    if not store.end_recall(recall_id, datetime.now(UTC)):
        raise HTTPException(404, "there is no open recall with this id")
    return {"id": recall_id}


class Node(BaseModel):
    id: str
    kind: Literal["symptom", "dtc", "fault", "check", "part", "component"]
    label: str


class Edge(BaseModel):
    source: str
    target: str
    weight: float | None = None


class Graph(BaseModel):
    nodes: list[Node]
    edges: list[Edge]


@app.get("/graph/{fault_id}")
def graph(fault_id: str, store: StoreDep) -> Graph:
    """The part of the knowledge graph around one fault."""
    k = store.knowledge()
    _require([fault_id], k.faults, "fault")
    f = k.faults[fault_id]
    nodes = [Node(id=f.id, kind="fault", label=f.name["en"])]
    edges = []
    for s, p in f.symptoms.items():
        nodes.append(Node(id=f"symptom:{s}", kind="symptom", label=k.symptoms[s].name["en"]))
        edges.append(Edge(source=f"symptom:{s}", target=f.id, weight=p))
    for d, p in f.dtcs.items():
        nodes.append(Node(id=f"dtc:{d}", kind="dtc", label=f"{d} {k.dtcs[d].name}"))
        edges.append(Edge(source=f"dtc:{d}", target=f.id, weight=p))
    for c, p in f.checks.items():
        if p >= 0.5:
            nodes.append(Node(id=f"check:{c}", kind="check", label=k.checks[c].ask["en"]))
            edges.append(Edge(source=f.id, target=f"check:{c}", weight=p))
    nodes.append(Node(id="component", kind="component", label=f"{f.system}: {f.component}"))
    edges.append(Edge(source=f.id, target="component"))
    for part in f.repair.parts:
        nodes.append(Node(id=f"part:{part}", kind="part", label=k.parts[part].name))
        edges.append(Edge(source=f.id, target=f"part:{part}"))
    return Graph(nodes=nodes, edges=edges)


# --- voice -------------------------------------------------------------------


@app.post("/voice/transcribe", dependencies=[Depends(paid_only)])
def transcribe(
    voice: VoiceDep,
    audio: Annotated[UploadFile, File()],
    lang: Annotated[Lang, Form()] = "en",
) -> dict:
    if not voice.can_listen:
        raise HTTPException(503, "no speech provider is configured")
    content = audio.file.read(MAX_AUDIO_BYTES + 1)
    if len(content) > MAX_AUDIO_BYTES:
        raise HTTPException(413, "audio is larger than 10 MB")
    if not content:
        raise HTTPException(422, "audio is empty")
    # Browsers send "audio/webm;codecs=opus". Providers expect the plain type.
    mime = (audio.content_type or "audio/webm").split(";")[0]
    try:
        text, provider = voice.transcribe(content, audio.filename or "speech.webm", mime, lang)
    except VoiceError as error:
        raise HTTPException(502, str(error)) from error
    return {"text": text, "provider": provider}


class SpeakIn(BaseModel):
    text: str = Field(min_length=1, max_length=2500)
    lang: Lang = "en"


@app.post("/voice/speak", dependencies=[Depends(paid_only)])
def speak(body: SpeakIn, voice: VoiceDep) -> dict:
    if not voice.can_speak:
        raise HTTPException(503, "no speech provider is configured")
    try:
        return {"audio": voice.speak(body.text, body.lang), "mime": "audio/wav"}
    except VoiceError as error:
        raise HTTPException(502, str(error)) from error
