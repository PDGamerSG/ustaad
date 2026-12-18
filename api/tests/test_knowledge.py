from datetime import UTC, datetime

from ustaad.demo_cases import CLUSTER, JOBS, generate
from ustaad.knowledge import load_seed

K = load_seed()


def test_core_languages_are_complete():
    for text in (
        [s.name for s in K.symptoms.values()]
        + [f.name for f in K.faults.values()]
        + [c.ask for c in K.checks.values()]
        + [s.text for s in K.safety.values()]
    ):
        assert {"en", "hi", "ta"} <= text.keys()


def test_every_fault_can_be_confirmed_and_repaired():
    for f in K.faults.values():
        assert max(f.checks.values()) >= 0.7, f.id
        assert len(f.repair.steps) >= 4, f.id


def test_every_symptom_and_check_is_used():
    assert {s for f in K.faults.values() for s in f.symptoms} == K.symptoms.keys()
    assert {c for f in K.faults.values() for c in f.checks} == K.checks.keys()


def test_high_voltage_faults_are_flagged():
    for f in K.faults.values():
        assert f.hv == (f.system == "High voltage"), f.id


def test_demo_cases_are_repeatable_and_labelled():
    now = datetime(2027, 1, 1, tzinfo=UTC)
    first = generate(K, now)
    assert first == generate(K, now)
    assert len(first) == JOBS + CLUSTER[3]
    assert {c.source for c in first} == {"demo"}
