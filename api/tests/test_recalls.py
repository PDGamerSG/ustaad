from test_api import client, sign_in  # noqa: F401
from test_notices import brand

RECALL = {
    "variant_id": "kiger-10t",
    "fault_id": "boost_hose_leak",
    "severity": "soon",
    "message": {"en": "Fit the stronger clamp.", "hi": "मज़बूत क्लैम्प लगाइए।"},
}
BUILT = {"built_from": "2026-03", "built_to": "2026-06"}


def start(client, **change) -> str:  # noqa: F811
    reply = client.post("/brand/recalls", json={**RECALL, **change}, headers=brand(client))
    assert reply.status_code == 201, reply.text
    return reply.json()["id"]


def waiting(client, variant="kiger-10t", **body) -> list[dict]:  # noqa: F811
    return client.post("/recalls/open", json={"variant_id": variant, **body}).json()


def settle(client, recall, result="done", passport=None, workshop="ws-rj-1"):  # noqa: F811
    body = {"result": result, "passport_id": passport}
    headers = sign_in(client, workshop)
    return client.post(f"/workshop/recalls/{recall}/result", json=body, headers=headers)


def test_from_the_manufacturer_to_the_passport(client):  # noqa: F811
    recall = start(client, **BUILT)
    [seen] = waiting(client, lang="hi")
    assert seen["message"] == RECALL["message"]["hi"]
    assert (seen["built_from"], seen["built_to"]) == ("2026-03", "2026-06")
    assert seen["parts"] == ["Turbo to intercooler hose with clamps"]
    assert waiting(client, "duster-13t") == []

    book = {"workshop_id": "ws-rj-1", "variant_id": "kiger-10t", "recall_id": recall}
    assert client.post("/bookings", json=book).status_code == 201
    [car] = client.get("/workshop/bookings", headers=sign_in(client)).json()
    assert car["recall"]["parts"] == seen["parts"]
    assert car["expected"] == [], "a recall says nothing about other faults"

    passport = settle(client, recall).json()["passport_id"]
    page = client.get(f"/passports/{passport}").json()
    assert page["recalls"] == [] and page["status"] == "empty"
    assert [(r["result"], r["workshop"]) for r in page["recalls_done"]] == [("done", "Jaipur")]
    assert waiting(client, passport_id=passport) == []
    assert len(waiting(client)) == 1, "other cars still need it"
    [numbers] = client.get("/insights").json()["recalls"]
    assert (numbers["cars"], numbers["done"], numbers["not_affected"]) == (1, 1, 0)


def test_a_buyer_sees_an_open_recall(client):  # noqa: F811
    job = {
        "variant_id": "kiger-10t",
        "fault_id": "boost_hose_leak",
        "outcome": "fixed",
        "minutes": 9,
    }
    passport = client.post("/cases", json=job, headers=sign_in(client)).json()["passport_id"]
    assert client.get(f"/passports/{passport}").json()["status"] == "clear"
    recall = start(client)
    page = client.get(f"/passports/{passport}").json()
    assert page["status"] == "check" and page["recalls"][0]["message"] == "Fit the stronger clamp."
    settle(client, recall, passport=passport)
    assert client.get(f"/passports/{passport}").json()["status"] == "clear"


def test_recall_work_does_not_teach_the_engine(client):  # noqa: F811
    look = {"variant_id": "kiger-10t", "symptoms": ["low_power"]}
    before = client.post("/diagnose", json=look).json()["candidates"]
    recall = start(client)
    for _ in range(30):
        settle(client, recall)
    assert client.post("/diagnose", json=look).json()["candidates"] == before
    insights = client.get("/insights").json()
    assert insights["jobs"] == 0 and insights["clusters"] == []
    assert insights["recalls"][0]["done"] == 30


def test_a_fleet_car_shows_and_clears_its_recall(client):  # noqa: F811
    fleet = client.post("/fleets", json={"name": "City Cabs"}).json()["id"]
    body = {"label": "Cab 1", "variant_id": "kiger-10t"}
    car = client.post(f"/fleets/{fleet}/cars", json=body).json()

    def board():
        return client.get(f"/fleets/{fleet}").json()["cars"][0]

    recall = start(client, severity="stop")
    assert board()["status"] == "stop" and board()["recalls"][0]["id"] == recall
    assert len(waiting(client, fleet_key=car["key"])) == 1
    book = f"/fleets/{fleet}/cars/{car['id']}/booking"
    assert client.post(book, json={"workshop_id": "ws-rj-1"}).status_code == 201
    [incoming] = client.get("/workshop/bookings", headers=sign_in(client)).json()
    assert incoming["recall"]["message"] == "Fit the stronger clamp."
    assert board()["booking"]["code"] == incoming["code"]
    settle(client, recall, passport=incoming["passport_id"])
    assert board()["status"] == "new" and board()["recalls"] == [] and board()["booking"] is None
    assert waiting(client, fleet_key=car["key"]) == []


def test_a_recall_never_hides_a_worse_problem(client):  # noqa: F811
    fleet = client.post("/fleets", json={"name": "Example", "example": True}).json()["id"]
    start(client, variant_id="triber-10", fault_id="water_pump_leak", severity="plan")
    cars = {c["label"]: c for c in client.get(f"/fleets/{fleet}").json()["cars"]}
    assert cars["Cab 02"]["status"] == "stop"
    assert cars["Cab 06"]["status"] == "plan", "a silent car still has an open recall"
    [numbers] = client.get("/insights").json()["recalls"]
    assert numbers["cars"] == 0, "example cars are not counted"


def test_the_worst_recall_comes_first(client):  # noqa: F811
    start(client, severity="plan")
    start(client, fault_id="turbo_seal_worn", severity="stop")
    assert [r["severity"] for r in waiting(client)] == ["stop", "plan"]


def test_only_the_manufacturer_starts_and_only_workshops_settle(client):  # noqa: F811
    assert client.post("/brand/recalls", json=RECALL).status_code == 401
    assert client.post("/brand/recalls", json=RECALL, headers=sign_in(client)).status_code == 401
    recall = start(client)
    url = f"/workshop/recalls/{recall}/result"
    assert client.post(url, json={"result": "done"}).status_code == 401
    assert client.post(f"/brand/recalls/{recall}/end").status_code == 401
    end = f"/brand/recalls/{recall}/end"
    assert client.post(end, headers=brand(client)).status_code == 200
    assert client.post(end, headers=brand(client)).status_code == 404
    assert waiting(client) == [] and settle(client, recall).status_code == 404


def test_bad_recalls_are_refused(client):  # noqa: F811
    me = brand(client)

    def send(**change):
        return client.post("/brand/recalls", json={**RECALL, **change}, headers=me).status_code

    assert send(variant_id="kwid-10") == 422  # this car has no turbo
    assert send(message={"hi": "मज़बूत क्लैम्प लगाइए।"}) == 422
    assert send(built_from="2026-13") == 422
    assert send(built_from="2026-06", built_to="2026-03") == 422
    recall = start(client)
    assert send() == 409
    assert settle(client, recall, "not_affected").status_code == 422, "it is for every car"
    assert settle(client, recall, passport="nope").status_code == 404
    other = client.post(
        "/cases",
        json={
            "variant_id": "kwid-10",
            "fault_id": "battery_weak",
            "outcome": "fixed",
            "minutes": 5,
        },
        headers=sign_in(client),
    ).json()["passport_id"]
    assert settle(client, recall, passport=other).status_code == 422
    book = {"workshop_id": "ws-rj-1", "variant_id": "kwid-10", "recall_id": recall}
    assert client.post("/bookings", json=book).status_code == 422


def test_a_car_from_other_months_is_not_affected(client):  # noqa: F811
    recall = start(client, **BUILT)
    passport = settle(client, recall, "not_affected").json()["passport_id"]
    assert waiting(client, passport_id=passport) == []
    settle(client, recall, "done", passport=passport)  # the first entry was a mistake
    [entry] = client.get(f"/passports/{passport}").json()["recalls_done"]
    assert entry["result"] == "done"
