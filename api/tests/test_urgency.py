import pytest

from ustaad.engine import Answer, Engine, Observations
from ustaad.knowledge import load_seed
from ustaad.models import Evidence
from ustaad.urgency import judge

K = load_seed()
ENGINE = Engine(K, Evidence())


def look(variant="kwid-10", **signs):
    level, causes = judge(ENGINE, Observations(variant_id=variant, **signs))
    return level, [f.id for f in causes]


@pytest.mark.parametrize(
    ("symptom", "expected"),
    [
        ("overheating", "stop"),
        ("oil_light", "stop"),
        ("soft_brake_pedal", "stop"),
        ("drove_through_water", "stop"),
        ("battery_light", "soon"),
        ("low_power", "soon"),
        ("tyre_warning", "soon"),
        ("fuel_smell", "stop"),  # a leak can burn
        ("burning_smell", "stop"),
        ("ac_not_cooling", "plan"),  # this once said "do not drive"
        ("weak_airflow", "plan"),
    ],
)
def test_one_sign(symptom, expected):
    assert look(symptoms=[symptom])[0] == expected


def test_a_second_fault_never_hides_a_danger():
    """For every pair of signs, the result is at least as serious as each sign alone."""
    order = ["plan", "soon", "stop"]
    symptoms = [s.id for s in K.symptoms_for("kiger-10t")]
    alone = {s: order.index(look("kiger-10t", symptoms=[s])[0]) for s in symptoms}
    for a in symptoms:
        for b in symptoms:
            both = order.index(look("kiger-10t", symptoms=[a, b])[0])
            assert both >= max(alone[a], alone[b]), (a, b)


def test_both_faults_are_named():
    flat = Answer(check_id="charging_low", result="yes", by_car=True)
    level, causes = look(symptoms=["overheating"], dtcs=["P0562"], answers=[flat])
    assert level == "stop"
    assert "alternator_failed" in causes
    assert any(K.faults[f].system == "Cooling" for f in causes)


def test_dangerous_faults_are_called_dangerous():
    for v in K.variants:
        for f in K.faults_for(v):
            if f.severity == "stop":
                signs = [s for s, p in f.symptoms.items() if p >= 0.5]
                assert look(v, symptoms=signs)[0] == "stop", (v, f.id)


def test_closed_jobs_never_lower_the_urgency():
    """Sixty wrong jobs once turned the oil warning into "tell us at the next service"."""
    n = 5000
    taught = Evidence(
        variant_fault={"kwid-10": {"cabin_filter_blocked": n}},
        fault={"cabin_filter_blocked": n},
        fault_symptom={"cabin_filter_blocked": {s.id: n for s in K.symptoms.values()}},
    )
    engine = Engine(K, taught)
    for s in ("oil_light", "soft_brake_pedal", "fuel_smell"):
        assert judge(engine, Observations(variant_id="kwid-10", symptoms=[s]))[0] == "stop"
