"""Everything a phone needs to diagnose without a network, in one language.

The browser has its own copy of the engine (web/lib/offline). The test fixture
made by `python -m ustaad.offline` proves that both give the same answers.
"""

import json
import random
from datetime import UTC, datetime
from pathlib import Path

from ustaad import engine
from ustaad.engine import Answer, Engine, Observations, Sign
from ustaad.language import Language, find_dtcs, match_symptoms
from ustaad.models import Evidence, Knowledge, Notice
from ustaad.notices import SHOW_FROM, relevant

FORMAT = 4
"""Raise this, and FORMAT in web/lib/offline/engine.ts, when the shape of the bundle changes.
Phones then drop the data that they have kept."""

FIXTURE = Path(__file__).parents[2] / "web" / "lib" / "offline" / "fixture.json"

LIMITS = [
    "PRIOR_STRENGTH",
    "VARIANT_STRENGTH",
    "LINK_STRENGTH",
    "SYMPTOM_LEAK",
    "DTC_LEAK",
    "CHECK_LEAK",
    "CAR_CHECK_LEAK",
    "UNKNOWN_PRIOR",
    "UNKNOWN_SYMPTOM",
    "UNKNOWN_DTC",
    "UNKNOWN_CHECK",
    "CONFIDENT",
    "LIKELY",
    "CONFIRMING_CHECK",
    "MIN_GAIN_BITS",
    "SETUP_MINUTES",
    "MAX_CHECKS",
]


def bundle(
    k: Knowledge, evidence: Evidence, language: Language, lang: str, notices: list[Notice]
) -> dict:
    def local(items: list) -> list[str]:
        return language.localise(items, lang)

    faults, checks, safety = list(k.faults.values()), list(k.checks.values()), k.safety.values()
    steps = iter(local([s for f in faults if not f.hv for s in f.repair.steps]))
    codes = local([f"{d.code} {d.name}" for d in k.dtcs.values()])
    return {
        "format": FORMAT,
        "lang": lang,
        "limits": {"SHOW_NOTICE_FROM": SHOW_FROM}
        | {name: getattr(engine, name) for name in LIMITS},
        "notices": [
            {
                "id": n.id,
                "variant_id": n.variant_id,
                "fault_id": n.fault_id,
                "message": text,
                "created_at": n.created_at.isoformat(),
            }
            for n, text in zip(notices, local([n.message for n in notices]), strict=True)
            if n.ended_at is None
        ],
        "tags": {v.id: v.tags for v in k.variants.values()},
        "words": {
            s.id: {
                "names": list(s.name.values()),
                "words": [w for ws in s.words.values() for w in ws],
            }
            for s in k.symptoms.values()
        },
        "check_first": {s.id: s.check_first for s in k.symptoms.values() if s.check_first},
        "danger": {v: _dangers(k, v) for v in k.variants},
        "symptoms": dict(
            zip(k.symptoms, local([s.name for s in k.symptoms.values()]), strict=True)
        ),
        "dtcs": dict(zip(k.dtcs, codes, strict=True)),
        "checks": {
            c.id: {
                "id": c.id,
                "ask": ask,
                "ask_en": c.ask["en"],
                "how": how,
                "how_en": c.how,
                "minutes": c.minutes,
                "runs_engine": c.runs_engine,
            }
            for c, ask, how in zip(
                checks, local([c.ask for c in checks]), local([c.how for c in checks]), strict=True
            )
        },
        "safety": [
            {"id": s.id, "text": text, "text_en": s.text["en"]}
            for s, text in zip(safety, local([s.text for s in safety]), strict=True)
        ],
        "faults": [
            {
                **f.model_dump(
                    include={
                        "id",
                        "system",
                        "component",
                        "applies",
                        "severity",
                        "rate",
                        "hv",
                        "symptoms",
                        "dtcs",
                        "checks",
                    }
                ),
                "name": name,
                "repair": {
                    "minutes": f.repair.minutes,
                    "tools": f.repair.tools,
                    # High voltage steps never leave the server without the safety answers.
                    "steps": []
                    if f.hv
                    else [{"text": next(steps), "text_en": s} for s in f.repair.steps],
                    "parts": [k.parts[p].model_dump() for p in f.repair.parts],
                },
            }
            for f, name in zip(faults, local([f.name for f in faults]), strict=True)
        ],
        "evidence": evidence.model_dump(),
    }


def _dangers(k: Knowledge, variant_id: str) -> list[str]:
    """Symptoms, codes and checks that alone mean "do not drive"."""
    signs = [Sign(kind="symptom", id=s.id) for s in k.symptoms_for(variant_id)]
    signs += [Sign(kind="dtc", id=d) for d in k.dtcs]
    signs += [Sign(kind="check", id=c) for c in k.checks]
    engine = Engine(k, Evidence())
    return [s.id for s in signs if engine.is_danger(variant_id, s)]


SAYINGS = [
    "Car has no power and there is a whistling sound, code p0299",
    "gaadi jhatka maarti, mileage kam",
    "गाड़ी झटके मार रही है और माइलेज कम है",
    "खड़ी गाड़ी में इंजन कांप रहा है",
    "வண்டியில் பிக்கப் இல்லை, விசில் சத்தம் வருது",
    "டிராஃபிக்ல வண்டி சூடாகிறது",
    "The AC is weak, back seat is fine",
    "steering vibrates at 90, brakes squeal",
    "car is not charging and range is low P0A7F P9999",
    "I want to go back to Chennai",
    "brakes are not working, pedal goes to the floor",
    "strong petrol smell and smoke from the bonnet",
    "डैशबोर्ड से जलने की बू आ रही है",
    "There is no check engine light and I don't see any white smoke, but it won't start",
    "The transmission suddenly began to slip. Brakes are not working!",
    "transmission is new. the car did slip",
    "the transmission was not slipping, no airflow from the blower",
    "not sure why, brakes squeal",
    "गाड़ी मेंmisfireहै कोडP0299नहीं",
]


def make_fixture() -> dict:
    """Random but repeatable jobs, with the answers of the Python engine."""
    from ustaad.config import Settings
    from ustaad.demo_cases import generate
    from ustaad.store.memory import MemoryStore

    store = MemoryStore()
    k = store.knowledge()
    store.add_cases(generate(k, datetime(2027, 1, 1, tzinfo=UTC)))
    evidence, language = store.evidence(), Language(Settings(_env_file=None, neo4j_uri=""))
    notices = [
        Notice(
            id="notice-1",
            variant_id="kiger-10t",
            fault_id="boost_hose_leak",
            message={"en": "Check the lower clamp first.", "hi": "पहले नीचे वाला क्लैम्प देखिए।"},
            created_at=datetime(2027, 1, 1, tzinfo=UTC),
        )
    ]
    rng, jobs = random.Random(5), []
    diagnose = Engine(k, evidence).diagnose
    for _ in range(300):
        variant = rng.choice(list(k.variants))
        fault = rng.choice(k.faults_for(variant))
        obs = Observations(
            variant_id=variant,
            symptoms=[s for s, p in fault.symptoms.items() if rng.random() < p],
            dtcs=[d for d, p in fault.dtcs.items() if rng.random() < p],
        )
        if rng.random() < 0.3:  # a second fault, so that signs do not fit together
            second = rng.choice(k.faults_for(variant))
            obs.symptoms = list(
                dict.fromkeys([*obs.symptoms, max(second.symptoms, key=second.symptoms.get)])
            )
        for _ in range(rng.randint(0, 6)):
            check = diagnose(obs).next_check
            if check is None:
                break
            result = rng.choices(["yes", "no", "skip"], [4, 5, 1])[0]
            obs.answers.append(Answer(check_id=check, result=result, by_car=rng.random() < 0.2))
        d = diagnose(obs)
        jobs.append(
            {
                "observations": obs.model_dump(),
                "status": d.status,
                "next_check": d.next_check,
                "also_check": [s.id for s in d.also_check],
                "unknown": d.unknown_probability,
                "candidates": [[c.fault_id, c.probability] for c in d.candidates],
                "notices": [
                    n.id
                    for n in relevant(
                        notices, variant, {c.fault_id: c.probability for c in d.candidates}
                    )
                ],
                "supports": [[r.supports for r in c.reasons] for c in d.candidates],
            }
        )
    return {
        "bundle": bundle(k, evidence, language, "hi", notices),
        "jobs": jobs,
        "sayings": [
            {
                "text": text,
                "variant_id": v,
                "symptoms": match_symptoms(text, k, v),
                "dtcs": find_dtcs(text, k),
            }
            for text in SAYINGS
            for v in ("kiger-10t", "kiger-10t-cvt", "kiger-ev")
        ],
    }


def dump(fixture: dict) -> str:
    return json.dumps(fixture, ensure_ascii=False, separators=(",", ":")) + "\n"


if __name__ == "__main__":
    FIXTURE.parent.mkdir(parents=True, exist_ok=True)
    FIXTURE.write_text(dump(make_fixture()), encoding="utf-8")
    print(f"wrote {FIXTURE}")
