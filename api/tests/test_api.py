import pytest
from fastapi.testclient import TestClient

from ustaad.auth import DEMO_CODE, Auth
from ustaad.config import Settings
from ustaad.knowledge import load_seed
from ustaad.language import Language
from ustaad.limits import Limiter
from ustaad.main import app, get_auth, get_language, get_limiter, get_store, get_voice
from ustaad.store.memory import MemoryStore
from ustaad.voice import Voice

K = load_seed()


@pytest.fixture
def client():
    store = MemoryStore()
    settings = Settings(_env_file=None)
    language, voice, auth = Language(settings), Voice(settings), Auth(settings)
    limiter = Limiter()
    app.dependency_overrides = {
        get_store: lambda: store,
        get_language: lambda: language,
        get_voice: lambda: voice,
        get_auth: lambda: auth,
        get_limiter: lambda: limiter,
    }
    # Not used as a context manager, so the real start-up does not run.
    yield TestClient(app)
    app.dependency_overrides = {}


def sign_in(client, workshop="ws-rj-1") -> dict:
    body = {"workshop_id": workshop, "code": DEMO_CODE}
    token = client.post("/workshop/sign-in", json=body).json()["token"]
    return {"Authorization": f"Bearer {token}"}


def test_full_job_in_hindi(client):
    heard = client.post(
        "/understand", json={"text": "पिकअप कम है और सीटी बजती है P0299", "variant_id": "kiger-10t"}
    ).json()
    state = {
        "variant_id": "kiger-10t",
        "symptoms": heard["symptoms"],
        "dtcs": heard["dtcs"],
        "answers": [],
        "lang": "hi",
    }
    truth = K.faults["boost_hose_leak"]
    for _ in range(6):
        d = client.post("/diagnose", json=state).json()
        if d["status"] != "ask":
            break
        check = d["next_check"]
        assert check["ask"] == K.checks[check["id"]].ask["hi"]
        yes = truth.checks.get(check["id"], 0) >= 0.5
        state["answers"].append({"check_id": check["id"], "result": "yes" if yes else "no"})
    assert d["status"] == "diagnosed"
    assert d["candidates"][0]["fault_id"] == "boost_hose_leak"

    repair = client.post(
        "/repair", json={"variant_id": "kiger-10t", "fault_id": "boost_hose_leak"}
    ).json()
    assert not repair["locked"]
    assert len(repair["steps"]) == len(truth.repair.steps)

    job = {
        "variant_id": "kiger-10t",
        "symptoms": heard["symptoms"],
        "dtcs": heard["dtcs"],
        "fault_id": "boost_hose_leak",
        "outcome": "fixed",
        "minutes": 30,
    }
    assert client.post("/cases", json=job).status_code == 401
    me = sign_in(client)
    assert client.post("/cases", json=job, headers=me).json()["fixed_before"] == 1
    assert client.post("/cases", json=job, headers=me).json()["fixed_before"] == 2
    assert client.get("/insights").json()["jobs"] == 2


def test_high_voltage_steps_stay_locked(client):
    ask = {"variant_id": "kiger-ev", "fault_id": "ev_interlock_open"}
    locked = client.post("/repair", json=ask).json()
    assert locked["locked"] and locked["steps"] == [] and locked["parts"] == []
    ids = [s["id"] for s in locked["safety"]]
    assert client.post("/repair", json={**ask, "confirmed": ids[:-1]}).json()["locked"]
    assert not client.post("/repair", json={**ask, "confirmed": ids}).json()["locked"]


def test_triage_tells_the_owner_to_stop(client):
    r = client.post(
        "/triage", json={"text": "brake pedal goes down, very soft", "variant_id": "kwid-10"}
    ).json()
    assert r["understood"]
    assert r["urgency"] == "stop"
    assert 0 < r["cost_low"] <= r["cost_high"]


def test_triage_from_a_tapped_warning_light(client):
    ask = {"variant_id": "kwid-10", "symptoms": ["oil_light"]}
    r = client.post("/triage", json=ask).json()
    assert r["urgency"] == "stop"
    assert r["causes"][0]["fault_id"] == "engine_oil_low"
    more = client.post("/triage", json={**ask, "text": "engine overheating"}).json()
    assert set(more["symptoms"]) == {"oil_light", "overheating"}
    assert not client.post("/triage", json={"variant_id": "kwid-10"}).json()["understood"]


def test_triage_admits_when_it_does_not_understand(client):
    r = client.post("/triage", json={"text": "hello there", "variant_id": "kwid-10"}).json()
    assert not r["understood"]
    assert r["urgency"] is None


@pytest.mark.parametrize(
    ("path", "body"),
    [
        ("/diagnose", {"variant_id": "nope"}),
        ("/diagnose", {"variant_id": "kwid-10", "symptoms": ["nope"]}),
        ("/diagnose", {"variant_id": "kwid-10", "lang": "xx"}),
        ("/repair", {"variant_id": "kwid-10", "fault_id": "boost_hose_leak"}),
    ],
)  # fmt: skip
def test_bad_input_is_refused(client, path, body):
    assert client.post(path, json=body).status_code == 422


def test_a_fixed_job_needs_a_fault(client):
    job, me = {"variant_id": "kwid-10", "minutes": 5}, sign_in(client)
    fixed = client.post("/cases", json={**job, "outcome": "fixed"}, headers=me)
    assert fixed.status_code == 422
    handover = client.post("/cases", json={**job, "outcome": "handover"}, headers=me)
    assert handover.status_code == 201


def test_voice_without_keys(client):
    audio = {"audio": ("a.webm", b"x", "audio/webm")}
    assert client.post("/voice/transcribe", files=audio).status_code == 503
    assert client.post("/voice/speak", json={"text": "hi"}).status_code == 503
    assert client.get("/health").json()["can_listen"] is False


def test_graph_edges_point_to_nodes(client):
    for fault_id in K.faults:
        g = client.get(f"/graph/{fault_id}").json()
        ids = {n["id"] for n in g["nodes"]}
        assert all(e["source"] in ids and e["target"] in ids for e in g["edges"])


def test_catalog_in_tamil(client):
    c = client.get("/catalog", params={"lang": "ta"}).json()
    assert len(c["languages"]) == 11
    names = {s["id"]: s["name"] for s in c["symptoms"]}
    assert names["whistle"] == K.symptoms["whistle"].name["ta"]
