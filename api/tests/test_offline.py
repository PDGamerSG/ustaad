from datetime import UTC, datetime, timedelta
from uuid import uuid4

from test_api import client, sign_in  # noqa: F401

from ustaad.offline import FIXTURE, dump, make_fixture

JOB = {"variant_id": "kwid-10", "fault_id": "battery_weak", "outcome": "fixed", "minutes": 9}


def test_the_fixture_for_the_browser_engine_is_current():
    assert FIXTURE.read_text(encoding="utf-8") == dump(make_fixture()), (
        "run: uv run python -m ustaad.offline"
    )


def test_bundle_speaks_the_language(client):  # noqa: F811
    b = client.get("/offline", params={"lang": "ta"}).json()
    leak = next(f for f in b["faults"] if f["id"] == "boost_hose_leak")
    assert leak["name"] == "டர்போ ஹோஸில் கசிவு"
    assert leak["repair"]["steps"][0]["text"] == "டர்போ பகுதி முழுமையாகக் குளிரட்டும்."
    assert b["catalog"]["languages"]


def test_high_voltage_steps_stay_on_the_server(client):  # noqa: F811
    faults = client.get("/offline").json()["faults"]
    assert {f["hv"] for f in faults} == {True, False}
    assert all(bool(f["repair"]["steps"]) != f["hv"] for f in faults)


def test_a_job_sent_twice_counts_once(client):  # noqa: F811
    me, day = sign_in(client), datetime.now(UTC) - timedelta(days=2)
    job = {**JOB, "id": str(uuid4()), "closed_at": day.isoformat()}
    first = client.post("/cases", json=job, headers=me).json()
    again = client.post("/cases", json=job, headers=me).json()
    assert first == again
    assert first["fixed_before"] == 1
    entry = client.get(f"/passports/{first['passport_id']}").json()["jobs"][0]
    assert datetime.fromisoformat(entry["date"]) == day
    other = sign_in(client, "ws-mh-1")
    assert client.post("/cases", json=job, headers=other).status_code == 409


def test_job_dates_are_limited(client):  # noqa: F811
    me, now = sign_in(client), datetime.now(UTC)
    old = {**JOB, "closed_at": (now - timedelta(days=40)).isoformat()}
    assert client.post("/cases", json=old, headers=me).status_code == 422
    ahead = {**JOB, "closed_at": (now + timedelta(days=3)).isoformat()}
    passport = client.post("/cases", json=ahead, headers=me).json()["passport_id"]
    date = client.get(f"/passports/{passport}").json()["jobs"][0]["date"]
    assert datetime.fromisoformat(date) <= datetime.now(UTC)
