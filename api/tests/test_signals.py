import re

import pytest
from fastapi.testclient import TestClient
from test_api import client  # noqa: F401

from ustaad.knowledge import load_seed
from ustaad.signals import Sample, evaluate, load_book, validate_book

K, BOOK = load_seed(), load_book()
ENGINE = "Vehicle.Powertrain.CombustionEngine."
RPM, THROTTLE, MAP = ENGINE + "Speed", ENGINE + "TPS", ENGINE + "MAP"
COOLANT, SPEED = ENGINE + "EngineCoolant.Temperature", "Vehicle.Speed"
BATTERY = "Vehicle.LowVoltageBattery.CurrentVoltage"
CELLS = "Vehicle.Powertrain.TractionBattery.CellVoltage."
TYRE = "Vehicle.Chassis.Axle.Row2.Wheel.Left.Tire.IsPressureLow"
HEALTHY = {RPM: 2000, COOLANT: 92, BATTERY: 14.1, SPEED: 50, THROTTLE: 20, MAP: 60}


def drive(seconds=60, step=1.0, **changes) -> list[Sample]:
    """`changes` maps a path to a value or to a function of time."""
    return [
        Sample(
            t=i * step,
            values={
                p: v(i * step) if callable(v) else v
                for p, v in {**HEALTHY, **changes.get("values", {})}.items()
            },
        )
        for i in range(int(seconds / step) + 1)
    ]


def hits(variant, samples):
    return {r.id for r in evaluate(BOOK, K, variant, samples).problems}


def test_rules_point_to_the_graph_and_speak_three_languages():
    validate_book(BOOK, K)
    actions = [r.action for r in BOOK.rules if r.action]
    for text in [r.text for r in BOOK.rules] + actions + [*BOOK.actions.values(), BOOK.code_stored]:
        assert {"en", "hi", "ta"} <= text.keys()


def test_signal_names_look_like_vss_paths():
    for paths in BOOK.signals.values():
        assert all(re.fullmatch(r"Vehicle(\.[A-Z][A-Za-z0-9]*)+", p) for p in paths)


def test_a_healthy_car_raises_nothing_and_answers_a_check():
    for variant in ("kwid-10", "kiger-10t"):
        e = evaluate(BOOK, K, variant, drive())
        assert e.problems == [] and e.symptoms == []
        assert [(a.check_id, a.result) for a in e.answers] == [("charging_low", "no")]
        assert e.moving


@pytest.mark.parametrize(
    ("variant", "values", "expected"),
    [
        ("kwid-10", {COOLANT: 118}, {"engine_hot"}),
        ("kwid-10", {COOLANT: lambda t: 118 if t > 55 else 95}, set()),  # only five seconds
        ("kwid-10", {BATTERY: 12.1}, {"not_charging"}),
        ("kwid-10", {BATTERY: 12.1, RPM: 0, SPEED: 0}, set()),  # engine off is normal
        ("kiger-10t", {THROTTLE: 95, RPM: 3200, MAP: 98}, {"boost_low"}),
        ("kiger-10t", {THROTTLE: 95, RPM: 3200, MAP: 170}, set()),
        ("kiger-10", {THROTTLE: 95, RPM: 3200, MAP: 98}, set()),  # no turbo
        (
            "kwid-10",
            {SPEED: 0, THROTTLE: 0, RPM: lambda t: 1050 if t % 2 else 650},
            {"idle_unstable"},
        ),
        ("kwid-10", {SPEED: 0, THROTTLE: 0, RPM: lambda t: 820 if t % 2 else 780}, set()),
        ("kwid-10", {RPM: lambda t: 220 if t == 1 else 800, BATTERY: 8.9}, {"weak_crank"}),
        ("kwid-10", {"Vehicle.Chassis.Axle.Row1.Wheel.Right.Brake.PadWear": 95}, {"pads_worn"}),
        ("kwid-10", {TYRE: True}, {"tyre_low"}),
        ("kwid-10", {TYRE: False}, set()),
        ("kwid-10", {ENGINE + "EngineOil.PressureStatus": "ALERT"}, {"oil_pressure_low"}),
        ("kwid-10", {ENGINE + "EngineOil.PressureStatus": "NORMAL"}, set()),
        ("kwid-10", {ENGINE + "EngineCoolant.Level": "LOW"}, {"coolant_low"}),
        ("kiger-ev", {SPEED: 0, CELLS + "Min": 3.6, CELLS + "Max": 3.82}, {"cells_uneven"}),
        ("kiger-ev", {SPEED: 0, CELLS + "Min": 3.80, CELLS + "Max": 3.81}, set()),
    ],
)  # fmt: skip
def test_rules(variant, values, expected):
    assert hits(variant, drive(values=values)) == expected


def test_a_lost_link_does_not_count_as_time():
    hot = drive(seconds=30, values={COOLANT: 118})
    assert hits("kwid-10", hot) == {"engine_hot"}
    assert hits("kwid-10", [hot[0], hot[-1]]) == set()


def post(client: TestClient, **body):  # noqa: F811
    samples = [s.model_dump() for s in body.pop("samples", [])]
    return client.post("/vehicle/assess", json={"samples": samples, **body}).json()


def test_driver_gets_one_line_while_moving_and_detail_when_parked(client):  # noqa: F811
    moving = post(client, variant_id="triber-10", samples=drive(values={COOLANT: 118}))
    assert moving["alert"]["title"] == "The engine is too hot"
    assert moving["alert"]["severity"] == "stop"
    assert moving["causes"] == [] and moving["findings"] == []
    parked = post(
        client,
        variant_id="triber-10",
        samples=drive(values={COOLANT: 118, SPEED: 0}),
        lang="hi",
    )
    assert parked["alert"]["title"] == "इंजन बहुत गरम है"
    assert parked["causes"] and parked["findings"]


def test_the_car_saves_the_mechanic_a_check(client):  # noqa: F811
    """A dead alternator. The workshop asks fewer questions when the car has measured."""
    truth = K.faults["alternator_failed"]

    def questions(answers):
        state = {"variant_id": "kwid-10", "dtcs": ["P0562"], "answers": list(answers)}
        for asked in range(10):
            d = client.post("/diagnose", json=state).json()
            if d["status"] != "ask":
                assert d["candidates"][0]["fault_id"] == truth.id
                return asked
            check = d["next_check"]["id"]
            yes = truth.checks.get(check, 0) >= 0.5
            state["answers"].append({"check_id": check, "result": "yes" if yes else "no"})

    seen = post(client, variant_id="kwid-10", samples=drive(values={BATTERY: 12.0}))
    assert seen["answers"] == [{"check_id": "charging_low", "result": "yes", "by_car": True}]
    assert questions(seen["answers"]) < questions([])


def test_healthy_car_and_unknown_codes(client):  # noqa: F811
    assert post(client, variant_id="kwid-10", samples=drive())["alert"] is None
    assert post(client, variant_id="kwid-10")["alert"] is None
    odd = post(client, variant_id="kwid-10", dtcs=["u3fff"])
    assert odd["unknown_dtcs"] == ["U3FFF"] and odd["alert"]["severity"] == "soon"


def test_spoken_symptom_is_judged_with_the_signals(client):  # noqa: F811
    r = post(client, variant_id="kwid-10", samples=drive(), symptoms=["drove_through_water"])
    assert r["alert"]["severity"] == "stop"


def test_a_problem_from_the_trip_is_still_there_at_the_stop(client):  # noqa: F811
    pull = drive(values={THROTTLE: 95, RPM: 3200, MAP: 98})
    moving = post(client, variant_id="kiger-10t", samples=pull)
    assert set(moving["trip"]) == {"boost_low", "charging_ok"}
    stopped = drive(values={SPEED: 0, THROTTLE: 0, RPM: 800, MAP: 35})
    assert post(client, variant_id="kiger-10t", samples=stopped)["alert"] is None
    parked = post(client, variant_id="kiger-10t", samples=stopped, trip=[*moving["trip"], "bogus"])
    assert parked["alert"] and parked["causes"]
    assert parked["answers"] == [{"check_id": "charging_low", "result": "no", "by_car": True}]
    assert "bogus" not in parked["trip"]


def test_a_driver_without_charging_is_not_told_to_switch_off(client):  # noqa: F811
    """The car would not start again. A hot engine is the opposite case."""
    flat = drive(values={BATTERY: 12.0})
    alert = post(client, variant_id="kwid-10", samples=flat, dtcs=["P0562"])["alert"]
    assert alert["severity"] == "soon"
    assert "do not switch off" in alert["action"]
    both = drive(values={BATTERY: 12.0, COOLANT: 120})
    alert = post(client, variant_id="kwid-10", samples=both)["alert"]
    assert (alert["severity"], alert["title"]) == ("stop", "The engine is too hot")
    assert "switch off" in alert["action"]


def test_a_measurement_alone_points_to_the_right_part(client):  # noqa: F811
    """No fault code yet, and a history with many weak batteries and one alternator."""
    from ustaad.engine import Answer, Engine, Observations
    from ustaad.models import Evidence

    counts = {f.id: 11 for f in K.faults_for("kwid-10")}
    counts |= {"battery_weak": 22, "alternator_failed": 1}
    learned = Evidence(variant_fault={"kwid-10": counts}, fault=counts)

    def first(by_car):
        seen = Answer(check_id="charging_low", result="yes", by_car=by_car)
        d = Engine(K, learned).diagnose(Observations(variant_id="kwid-10", answers=[seen]))
        return d.candidates[0]

    assert first(by_car=True).fault_id == "alternator_failed"
    assert first(by_car=True).probability > first(by_car=False).probability
    parked = drive(values={BATTERY: 12.0, SPEED: 0})
    flat = post(client, variant_id="kwid-10", samples=parked)
    assert flat["causes"][0]["fault_id"] == "alternator_failed"


def test_a_missed_speed_value_does_not_make_the_car_parked():
    samples = drive(seconds=20, values={SPEED: 90})
    del samples[-1].values[SPEED]
    assert evaluate(BOOK, K, "kwid-10", samples).moving
    for s in samples:
        s.values.pop(SPEED, None)
    assert evaluate(BOOK, K, "kwid-10", samples).moving
    assert not evaluate(BOOK, K, "kwid-10", []).moving


def test_a_wheel_that_sends_text_does_not_break_the_others():
    wheel = "Vehicle.Chassis.Axle.Row1.Wheel."
    values = {f"{wheel}Left.Brake.PadWear": "n/a", f"{wheel}Right.Brake.PadWear": 95}
    assert hits("kwid-10", drive(values=values)) == {"pads_worn"}


def test_an_unknown_code_never_lowers_the_advice(client):  # noqa: F811
    def severity(*codes):
        body = {"variant_id": "kwid-10", "dtcs": codes}
        return client.post("/vehicle/assess", json=body).json()["alert"]["severity"]

    assert severity("P0133") == "plan"
    assert severity("P0133", "C0035") == "soon"
