import time
from datetime import UTC, datetime, timedelta

from test_api import client, sign_in  # noqa: F401

from ustaad.engine import Answer
from ustaad.fleet import QUIET_AFTER, report, status_without_problem, worth_writing
from ustaad.main import MAX_FLEET_CARS
from ustaad.models import FleetCar

VOLTAGE = "Vehicle.LowVoltageBattery.CurrentVoltage"
RPM = "Vehicle.Powertrain.CombustionEngine.Speed"
SPEED = "Vehicle.Speed"


def make(client, label="Cab 1", variant="kwid-10") -> tuple[str, dict]:  # noqa: F811
    fleet = client.post("/fleets", json={"name": "City Cabs"}).json()["id"]
    body = {"label": label, "variant_id": variant}
    return fleet, client.post(f"/fleets/{fleet}/cars", json=body).json()


def drive(client, key, volts=14.1, variant="kwid-10", **body) -> dict:  # noqa: F811
    values = {SPEED: 50, RPM: 2000, VOLTAGE: volts}
    samples = [{"t": t, "values": values} for t in range(40)]
    send = {"variant_id": variant, "samples": samples, "fleet_key": key, **body}
    return client.post("/vehicle/assess", json=send).json()


def only_car(client, fleet, **params) -> dict:  # noqa: F811
    [car] = client.get(f"/fleets/{fleet}", params=params).json()["cars"]
    return car


def test_from_a_weak_signal_to_a_clear_board(client):  # noqa: F811
    fleet, car = make(client)
    assert only_car(client, fleet)["status"] == "new"
    assert drive(client, car["key"])["in_fleet"]
    assert only_car(client, fleet)["status"] == "ok"

    drive(client, car["key"], volts=11.9)
    seen = only_car(client, fleet)
    assert seen["status"] == "soon"
    assert seen["signs"] == ["The battery is not charging"]
    assert seen["causes"][0]["name"] == "Alternator not charging"
    assert 0 < seen["cost_low"] <= seen["cost_high"]

    book = f"/fleets/{fleet}/cars/{car['id']}/booking"
    booking = client.post(book, json={"workshop_id": "ws-rj-1"}).json()
    assert client.post(book, json={"workshop_id": "ws-rj-1"}).status_code == 409
    jaipur = sign_in(client)
    [incoming] = client.get("/workshop/bookings", headers=jaipur).json()
    assert incoming["code"] == booking["code"]
    assert only_car(client, fleet)["booking"]["status"] == "waiting"

    job = {
        "variant_id": "kwid-10",
        "fault_id": seen["causes"][0]["fault_id"],
        "minutes": 40,
        "passport_id": incoming["passport_id"],
    }
    tried = {**job, "outcome": "not_fixed"}
    client.post("/cases", json=tried, headers=jaipur).raise_for_status()
    assert only_car(client, fleet)["status"] == "soon", "the car is not fixed yet"
    fixed = {**job, "outcome": "fixed"}
    client.post("/cases", json=fixed, headers=jaipur).raise_for_status()
    after = only_car(client, fleet)
    assert (after["status"], after["booking"], after["signs"]) == ("ok", None, [])
    drive(client, car["key"])
    assert only_car(client, fleet)["status"] == "ok"


def test_a_problem_stays_after_a_restart_until_it_is_repaired(client):  # noqa: F811
    fleet, car = make(client)
    drive(client, car["key"], volts=11.9)
    drive(client, car["key"])
    assert only_car(client, fleet)["status"] == "soon"
    client.post(f"/fleets/{fleet}/cars/{car['id']}/repaired").raise_for_status()
    assert only_car(client, fleet)["status"] == "ok"
    drive(client, car["key"], volts=11.9)
    assert only_car(client, fleet)["status"] == "soon", "it comes back if it was not repaired"


def test_the_fleet_gets_no_speed_place_or_driver(client):  # noqa: F811
    fleet, car = make(client)
    drive(client, car["key"], volts=11.9)
    board = client.get(f"/fleets/{fleet}").text.lower()
    for word in ("speed", "place", "driver", "latitude", "trip", "moving"):
        assert word not in board
    assert car["key"] not in board, "the board must not give away the key of a car"


def test_a_code_that_the_graph_does_not_know_is_not_hidden(client):  # noqa: F811
    fleet, car = make(client)
    drive(client, car["key"], dtcs=["P1ABC", "<script>"])
    seen = only_car(client, fleet)
    assert seen["status"] == "soon" and seen["signs"] == ["P1ABC"]


def test_only_the_right_car_can_report(client):  # noqa: F811
    fleet, car = make(client)
    assert not drive(client, "wrong", volts=11.9)["in_fleet"]
    assert not drive(client, car["key"], volts=11.9, variant="triber-10")["in_fleet"]
    assert not drive(client, None, volts=11.9)["in_fleet"]
    assert only_car(client, fleet)["status"] == "new"
    join = client.get(f"/fleet-cars/{car['key']}").json()
    assert join == {"fleet": "City Cabs", "label": "Cab 1", "variant_id": "kwid-10"}
    other, _ = make(client)
    for action in ("remove", "repaired"):
        assert client.post(f"/fleets/{other}/cars/{car['id']}/{action}").status_code == 404
    client.post(f"/fleets/{fleet}/cars/{car['id']}/remove").raise_for_status()
    assert not drive(client, car["key"])["in_fleet"]


def test_the_example_board_puts_danger_first(client):  # noqa: F811
    fleet = client.post("/fleets", json={"name": "Example", "example": True}).json()["id"]
    cars = client.get(f"/fleets/{fleet}", params={"lang": "hi"}).json()["cars"]
    assert [c["status"] for c in cars][:2] == ["stop", "soon"]
    assert [c["status"] for c in cars][-3:] == ["ok"] * 3
    assert "quiet" in [c["status"] for c in cars]
    assert not cars[0]["signs"][0].isascii(), "the signs are in the chosen language"
    client.post(f"/fleets/{fleet}/forget").raise_for_status()
    assert client.get(f"/fleets/{fleet}").status_code == 404


def test_bad_input_is_refused(client):  # noqa: F811
    assert client.post("/fleets", json={"name": "  "}).status_code == 422
    fleet, car = make(client)
    cars = f"/fleets/{fleet}/cars"
    same = {"label": "cab 1 ", "variant_id": "kwid-10"}
    assert client.post(cars, json=same).status_code == 409
    assert client.post(cars, json={"label": "x", "variant_id": "x"}).status_code == 422
    booking = {"workshop_id": "ws-rj-1"}
    assert client.post(f"{cars}/{car['id']}/booking", json=booking).status_code == 422
    assert client.get("/fleets/nope").status_code == 404
    assert client.get("/fleet-cars/nope").status_code == 404


def test_a_full_board_is_still_fast(client):  # noqa: F811
    fleet, _ = make(client)
    for i in range(2, MAX_FLEET_CARS + 1):
        body = {"label": f"Cab {i}", "variant_id": "duster-13t"}
        car = client.post(f"/fleets/{fleet}/cars", json=body).json()
        drive(client, car["key"], variant="duster-13t", dtcs=["P0299", "P0217"])
    body = {"label": "one more", "variant_id": "kwid-10"}
    assert client.post(f"/fleets/{fleet}/cars", json=body).status_code == 429
    start = time.process_time()  # not disturbed by other programs
    assert len(client.get(f"/fleets/{fleet}").json()["cars"]) == MAX_FLEET_CARS
    assert time.process_time() - start < 2


CAR = FleetCar(id="1", key="k", fleet_id="f", label="Cab", variant_id="kwid-10", passport_id="p")


def test_the_graph_is_not_written_each_second():
    now = datetime.now(UTC)
    first = report(CAR, [], [], [], [], now)
    assert worth_writing(CAR, first)
    second = report(first, [], [], [], [], now + timedelta(seconds=1))
    assert not worth_writing(first, second)
    assert worth_writing(first, report(first, ["overheating"], [], [], [], now))
    assert worth_writing(first, report(first, [], [], [], [], now + timedelta(minutes=2)))


def test_a_problem_wins_over_a_later_normal_value():
    now = datetime.now(UTC)
    bad = report(CAR, [], [], [], [Answer(check_id="charging_low", result="yes")], now)
    later = report(bad, [], [], [], [Answer(check_id="charging_low", result="no")], now)
    assert later.checks == {"charging_low": "yes"} and later.since == now


def test_an_old_good_report_does_not_count_as_good():
    now = datetime.now(UTC)
    old = CAR.model_copy(update={"seen_at": now - QUIET_AFTER - timedelta(minutes=1)})
    assert status_without_problem(old, now) == "quiet"


def test_a_booking_from_the_car_belongs_to_the_same_car(client):  # noqa: F811
    fleet, car = make(client)
    drive(client, car["key"], volts=11.9)
    book = {
        "workshop_id": "ws-rj-1",
        "variant_id": "kwid-10",
        "answers": [{"check_id": "charging_low", "result": "yes"}],
        "fleet_key": car["key"],
    }
    code = client.post("/bookings", json=book).json()["code"]
    seen = only_car(client, fleet)
    assert seen["booking"]["code"] == code
    jaipur = sign_in(client)
    [incoming] = client.get("/workshop/bookings", headers=jaipur).json()
    assert incoming["passport_id"] == seen["passport_id"]
    job = {
        "variant_id": "kwid-10",
        "fault_id": seen["causes"][0]["fault_id"],
        "outcome": "fixed",
        "minutes": 40,
        "passport_id": incoming["passport_id"],
    }
    client.post("/cases", json=job, headers=jaipur).raise_for_status()
    assert only_car(client, fleet)["status"] == "ok"


def test_a_repair_clears_only_what_it_explains(client):  # noqa: F811
    fleet, car = make(client)
    drive(client, car["key"], symptoms=["soft_brake_pedal", "weak_airflow"])
    assert only_car(client, fleet)["status"] == "stop"

    def fix(fault):
        passport = only_car(client, fleet)["passport_id"]
        job = {"variant_id": "kwid-10", "fault_id": fault, "outcome": "fixed", "minutes": 5}
        body = {**job, "passport_id": passport}
        assert client.post("/cases", json=body, headers=sign_in(client)).status_code == 201

    fix("cabin_filter_blocked")
    seen = only_car(client, fleet)
    assert (seen["status"], seen["signs"]) == ("stop", ["Brake pedal feels soft or sinks"])
    # The problem that was repaired comes back. The old job must not hide it.
    drive(client, car["key"], symptoms=["weak_airflow"])
    assert len(only_car(client, fleet)["signs"]) == 2
    fix("brake_fluid_air")
    fix("cabin_filter_blocked")
    assert only_car(client, fleet)["status"] == "ok"
