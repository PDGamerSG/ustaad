from datetime import UTC, datetime, timedelta

from test_api import client, sign_in  # noqa: F401

from ustaad.auth import DEMO_CODE, Auth
from ustaad.config import Settings
from ustaad.main import app, get_auth
from ustaad.models import Case, Notice
from ustaad.notices import result

NOTICE = {
    "variant_id": "kiger-10t",
    "fault_id": "boost_hose_leak",
    "message": {"en": "Check the lower clamp first.", "hi": "पहले नीचे वाला क्लैम्प देखिए।"},
}
LEAK = {"variant_id": "kiger-10t", "symptoms": ["low_power", "whistle"], "dtcs": ["P0299"]}


def brand(client) -> dict:  # noqa: F811
    token = client.post("/brand/sign-in", json={"code": DEMO_CODE}).json()["token"]
    return {"Authorization": f"Bearer {token}"}


def test_a_mechanic_sees_the_notice_at_the_right_moment(client):  # noqa: F811
    before = client.post("/diagnose", json=LEAK).json()
    assert before["notices"] == []
    sent = client.post("/brand/notices", json=NOTICE, headers=brand(client))
    assert sent.status_code == 201

    after = client.post("/diagnose", json={**LEAK, "lang": "hi"}).json()
    assert [n["message"] for n in after["notices"]] == [NOTICE["message"]["hi"]]
    assert [c["probability"] for c in after["candidates"]] == [
        c["probability"] for c in before["candidates"]
    ]
    other_fault = {"variant_id": "kiger-10t", "symptoms": ["ac_not_cooling"]}
    assert client.post("/diagnose", json=other_fault).json()["notices"] == []
    other_car = {**LEAK, "variant_id": "duster-13t"}
    assert client.post("/diagnose", json=other_car).json()["notices"] == []
    assert client.get("/offline").json()["notices"][0]["message"] == NOTICE["message"]["en"]

    end = f"/brand/notices/{sent.json()['id']}/end"
    assert client.post(end, headers=brand(client)).status_code == 200
    assert client.post(end, headers=brand(client)).status_code == 404
    assert client.post("/diagnose", json=LEAK).json()["notices"] == []
    assert client.get("/offline").json()["notices"] == []


def test_only_the_manufacturer_can_send(client):  # noqa: F811
    workshop = sign_in(client)
    assert client.post("/brand/notices", json=NOTICE).status_code == 401
    assert client.post("/brand/notices", json=NOTICE, headers=workshop).status_code == 401
    job = {"variant_id": "kwid-10", "fault_id": "battery_weak", "outcome": "fixed", "minutes": 5}
    assert client.post("/cases", json=job, headers=brand(client)).status_code == 401


def test_bad_notices_are_refused(client):  # noqa: F811
    me = brand(client)

    def send(**change):
        return client.post("/brand/notices", json={**NOTICE, **change}, headers=me).status_code

    assert send(variant_id="kwid-10") == 422  # this car has no turbo
    assert send(message={"hi": "पहले क्लैम्प देखिए।"}) == 422
    assert send(message={"en": "x"}) == 422
    assert send(message={"en": "Check the clamp.", "xx": "Check the clamp."}) == 422
    assert send() == 201
    assert send() == 409


def test_field_data_is_private_outside_the_demo(client):  # noqa: F811
    assert client.get("/insights").status_code == 200
    real = Auth(
        Settings(_env_file=None, workshop_codes={"ws-tn-1": "a"}, brand_code="b", secret_key="k")
    )
    app.dependency_overrides[get_auth] = lambda: real
    assert client.get("/insights").status_code == 401
    token = client.post("/brand/sign-in", json={"code": "b"}).json()["token"]
    headers = {"Authorization": f"Bearer {token}"}
    assert client.get("/insights", headers=headers).status_code == 200


def test_result_compares_before_and_since():
    sent = datetime(2027, 1, 1, tzinfo=UTC)

    def case(day, outcome, fault="boost_hose_leak"):
        return Case(
            id=str(day),
            variant_id="kiger-10t",
            workshop_id="ws-rj-1",
            fault_id=fault,
            outcome=outcome,
            minutes=30,
            closed_at=sent + timedelta(days=day),
        )

    cases = [
        case(-40, "fixed"),  # too long ago
        case(-9, "not_fixed"),
        case(-3, "fixed"),
        case(1, "fixed"),
        case(2, "fixed", fault="turbo_seal_worn"),
        case(30, "not_fixed"),
    ]
    notice = Notice(id="n", created_at=sent, **NOTICE)
    r = result(notice, cases)
    assert (r.jobs_before, r.fixed_before, r.jobs_since, r.fixed_since) == (2, 1, 2, 1)
    ended = notice.model_copy(update={"ended_at": sent + timedelta(days=10)})
    assert result(ended, cases).jobs_since == 1
