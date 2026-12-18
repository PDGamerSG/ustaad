import pytest

from ustaad.engine import MAX_CHECKS, Answer, Engine, Observations
from ustaad.evaluate import evaluate
from ustaad.knowledge import load_seed
from ustaad.models import Evidence

K = load_seed()


@pytest.fixture
def engine():
    return Engine(K, Evidence())


def obs(variant="kiger-10t", symptoms=(), dtcs=(), answers=()):
    return Observations(
        variant_id=variant,
        symptoms=list(symptoms),
        dtcs=list(dtcs),
        answers=[Answer(check_id=c, result=r) for c, r in answers],
    )


def test_asks_for_a_symptom_first(engine):
    assert engine.diagnose(obs()).status == "need_symptom"


def test_boost_leak_is_found_and_confirmed(engine):
    first = engine.diagnose(obs(symptoms=["low_power", "whistle"], dtcs=["P0299"]))
    assert first.candidates[0].fault_id == "boost_hose_leak"
    assert first.status == "ask"
    assert first.next_check == "boost_hose_oil"
    done = engine.diagnose(
        obs(
            symptoms=["low_power", "whistle"],
            dtcs=["P0299"],
            answers=[("boost_hose_oil", "yes")],
        )
    )
    assert done.status == "diagnosed"
    assert done.candidates[0].fault_id == "boost_hose_leak"


def test_symptoms_alone_never_close_a_diagnosis(engine):
    for variant in K.variants:
        for f in K.faults_for(variant):
            d = engine.diagnose(obs(variant, f.symptoms, f.dtcs))
            assert d.status != "diagnosed", f.id


def test_a_no_answer_lowers_the_fault(engine):
    before = engine.posterior(obs(symptoms=["low_power", "whistle"]))
    after = engine.posterior(
        obs(symptoms=["low_power", "whistle"], answers=[("boost_hose_oil", "no")])
    )
    assert after["boost_hose_leak"] < before["boost_hose_leak"]


def test_skipped_checks_change_nothing_and_are_not_repeated(engine):
    base = obs(symptoms=["overheating"])
    check = engine.diagnose(base).next_check
    skipped = obs(symptoms=["overheating"], answers=[(check, "skip")])
    skipped.variant_id = base.variant_id
    assert engine.posterior(skipped) == engine.posterior(base)
    assert engine.diagnose(skipped).next_check != check


def test_contradicting_evidence_goes_to_the_hotline(engine):
    """Every check says no, so the engine must admit that it does not know."""
    o = obs("kwid-10", ["brake_squeal", "fuel_smell", "hum_with_speed"])
    for _ in range(40):
        d = engine.diagnose(o)
        if d.status != "ask":
            break
        o.answers.append(Answer(check_id=d.next_check, result="no"))
    assert d.status == "handover"
    assert len(o.answers) <= MAX_CHECKS


def test_only_faults_of_the_variant_are_considered(engine):
    ids = set(engine.posterior(obs("kwid-10", ["low_power"])))
    assert "boost_hose_leak" not in ids
    assert "ev_interlock_open" not in ids


def test_field_cases_change_the_ranking():
    o = obs("kwid-10", ["overheating"])
    before = Engine(K, Evidence()).posterior(o)
    learned = Evidence(
        variant_fault={"kwid-10": {"water_pump_leak": 40}},
        fault={"water_pump_leak": 40},
        fault_symptom={"water_pump_leak": {"overheating": 38}},
    )
    after = Engine(K, learned).posterior(o)
    assert after["water_pump_leak"] > 2 * before["water_pump_leak"]


def test_simulated_cars():
    score = evaluate(K, 600)
    assert score.correct / score.cars > 0.85
    assert score.wrong / score.cars < 0.08
    assert score.average_checks < 5
