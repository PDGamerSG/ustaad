from test_api import client, sign_in  # noqa: F401

from ustaad.main import MAX_OPEN_BOOKINGS

HOT = {"workshop_id": "ws-rj-1", "variant_id": "kiger-10t"}
LEAK = {**HOT, "symptoms": ["low_power", "whistle"], "dtcs": ["P0299"]}


def test_the_part_is_ready_when_the_car_arrives(client):  # noqa: F811
    booked = client.post("/bookings", json=LEAK).json()
    assert len(booked["code"]) == 4 and booked["status"] == "waiting"

    jaipur = sign_in(client, "ws-rj-1")
    [car] = client.get("/workshop/bookings", params={"lang": "hi"}, headers=jaipur).json()
    assert car["code"] == booked["code"]
    assert car["expected"][0]["name"] == "टर्बो होज़ में लीक"
    assert car["expected"][0]["parts"] == ["Turbo to intercooler hose with clamps"]

    change = f"/workshop/bookings/{booked['id']}"
    assert client.post(change, json={"status": "part_ready"}, headers=jaipur).status_code == 200
    assert client.get(f"/bookings/{booked['id']}").json()["status"] == "part_ready"
    client.post(change, json={"status": "arrived"}, headers=jaipur)
    assert client.get("/workshop/bookings", headers=jaipur).json() == []


def test_measurements_of_the_car_come_along(client):  # noqa: F811
    body = {
        "workshop_id": "ws-tn-1",
        "variant_id": "kwid-10",
        "answers": [{"check_id": "charging_low", "result": "yes"}],
    }
    assert client.post("/bookings", json=body).status_code == 201
    [car] = client.get("/workshop/bookings", headers=sign_in(client, "ws-tn-1")).json()
    assert car["answers"] == [{"check_id": "charging_low", "result": "yes", "by_car": True}]
    assert car["expected"][0]["name"] == "Alternator not charging"


def test_other_workshops_cannot_see_or_change_it(client):  # noqa: F811
    booked = client.post("/bookings", json=LEAK).json()
    pune = sign_in(client, "ws-mh-1")
    assert client.get("/workshop/bookings", headers=pune).json() == []
    change = f"/workshop/bookings/{booked['id']}"
    assert client.post(change, json={"status": "arrived"}, headers=pune).status_code == 404
    assert client.get("/workshop/bookings").status_code == 401


def test_bad_bookings_are_refused(client):  # noqa: F811
    assert client.post("/bookings", json=HOT).status_code == 422
    assert client.post("/bookings", json={**LEAK, "workshop_id": "x"}).status_code == 422
    assert client.post("/bookings", json={**LEAK, "passport_id": "x"}).status_code == 404
    assert client.get("/bookings/nope").status_code == 404


def book_from(client, address: str):  # noqa: F811
    return client.post("/bookings", json=LEAK, headers={"X-Forwarded-For": address})


def test_one_person_cannot_fill_a_workshop(client):  # noqa: F811
    replies = [book_from(client, "10.0.0.1").status_code for _ in range(21)]
    assert replies == [201] * 20 + [429]
    assert book_from(client, "10.0.0.1, 10.0.0.2").status_code == 201
    assert book_from(client, "10.0.0.3, 10.0.0.1").status_code == 429  # a made-up first address


def test_the_list_of_a_workshop_has_an_end(client):  # noqa: F811
    replies = [book_from(client, f"10.0.1.{i}") for i in range(MAX_OPEN_BOOKINGS + 1)]
    assert replies[-1].status_code == 429
    codes = [r.json()["code"] for r in replies[:-1]]
    assert len(set(codes)) == MAX_OPEN_BOOKINGS
