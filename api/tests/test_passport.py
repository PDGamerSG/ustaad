from datetime import UTC, datetime, timedelta

from test_api import client, sign_in  # noqa: F401

from ustaad.knowledge import load_seed
from ustaad.models import Case
from ustaad.passport import review

K = load_seed()
START = datetime(2027, 1, 1, tzinfo=UTC)


def case(day, fault, outcome="fixed", km=None, symptoms=()) -> Case:
    return Case(
        id=f"c{day}",
        variant_id="kwid-10",
        workshop_id="ws-tn-1",
        fault_id=fault,
        outcome=outcome,
        minutes=20,
        closed_at=START + timedelta(days=day),
        odometer_km=km,
        symptoms=list(symptoms),
    )


def test_a_good_history_is_clear():
    r = review(K, [case(1, "battery_weak", km=10_000), case(90, "brake_pads_worn", km=18_000)])
    assert (r.status, r.confirmed_repairs) == ("clear", 2)
    assert review(K, []).status == "empty"


def test_a_fault_stays_open_until_it_is_fixed():
    first = case(1, "boost_hose_leak", "not_fixed")
    assert review(K, [first]).open_faults == ["boost_hose_leak"]
    assert review(K, [first, case(2, "boost_hose_leak")]).status == "clear"
    back = [case(1, "boost_hose_leak"), case(9, "boost_hose_leak", "not_fixed")]
    assert review(K, back).open_faults == ["boost_hose_leak"]


def test_a_hotline_job_needs_an_explanation():
    unknown = case(1, None, "handover")
    assert review(K, [unknown]).unexplained == 1
    assert review(K, [unknown, case(2, "battery_weak")]).status == "clear"


def test_a_danger_that_no_repair_explains_stays_visible():
    plugs = case(1, "spark_plug_worn", symptoms=["jerk_acceleration", "soft_brake_pedal"])
    r = review(K, [plugs])
    assert r.status == "check"
    assert [s.id for s in r.open_signs] == ["soft_brake_pedal"]
    assert review(K, [plugs, case(2, "brake_fluid_air")]).status == "clear"


def test_an_odometer_that_goes_back_is_shown():
    r = review(
        K,
        [
            case(1, "battery_weak", km=82_000),
            case(50, "brake_pads_worn", km=41_000),
            case(60, "ac_gas_low", km=42_000),
        ],
    )
    assert r.status == "check"
    assert [(d.before_km, d.after_km) for d in r.odometer_drops] == [(82_000, 41_000)]


def test_passport_over_two_workshops(client):  # noqa: F811
    job = {
        "variant_id": "kwid-10",
        "fault_id": "battery_weak",
        "outcome": "fixed",
        "minutes": 20,
        "odometer_km": 30_000,
    }
    first = client.post("/cases", json=job, headers=sign_in(client, "ws-tn-1")).json()
    link = first["passport_id"]
    assert len(link) >= 20
    second = {**job, "fault_id": "brake_pads_worn", "odometer_km": 34_000, "passport_id": link}
    pune = sign_in(client, "ws-mh-1")
    assert client.post("/cases", json=second, headers=pune).json()["passport_id"] == link

    p = client.get(f"/passports/{link}", params={"lang": "hi"}).json()
    assert p["status"] == "clear"
    assert [j["workshop"] for j in p["jobs"]] == ["Pune West", "Chennai Central"]
    assert p["jobs"][0]["fault"] == "घिसे हुए ब्रेक पैड"
    assert p["jobs"][0]["parts"] == ["Front brake pad set"]

    other_car = {**second, "variant_id": "kiger-10"}
    assert client.post("/cases", json=other_car, headers=pune).status_code == 422
    missing = {**second, "passport_id": "nope"}
    assert client.post("/cases", json=missing, headers=pune).status_code == 404
    assert client.get("/passports/nope").status_code == 404
