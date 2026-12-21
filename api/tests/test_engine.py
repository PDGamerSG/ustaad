import pytest

from ustaad.engine import MAX_CHECKS, Answer, Engine, Observations, Sign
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


def counts(**by_variant) -> Evidence:
    """Evidence with only fault counts, for example kwid_10={"battery_weak": 22}."""
    variant_fault = {v.replace("_", "-"): c for v, c in by_variant.items()}
    fault: dict[str, int] = {}
    for c in variant_fault.values():
        for f, n in c.items():
            fault[f] = fault.get(f, 0) + n
    return Evidence(variant_fault=variant_fault, fault=fault)


def test_one_unlucky_count_does_not_hide_a_fault():
    """Similar cars show that the alternator fails, even if this car saw it only once."""
    here = {"battery_weak": 22, "alternator_failed": 1, "spark_plug_worn": 300}
    similar = {"battery_weak": 22, "alternator_failed": 12, "spark_plug_worn": 300}
    alone = Engine(K, counts(kwid_10=here))
    shared = Engine(K, counts(kwid_10=here, triber_10=similar, kiger_10=similar))
    o = obs("kwid-10", ["battery_light"])
    assert shared.posterior(o)["alternator_failed"] > alone.posterior(o)["alternator_failed"]


def test_a_fault_of_one_car_is_learned_for_that_car():
    normal = {"spark_plug_worn": 100, "boost_hose_leak": 3}
    rising = {"spark_plug_worn": 100, "boost_hose_leak": 40}
    e = Engine(K, counts(duster_13t=normal, kiger_10t=rising))
    leak = {v: e._priors(v, K.faults_for(v))["boost_hose_leak"] for v in e.e.variant_fault}
    seed = Engine(K, Evidence())._priors("kiger-10t", K.faults_for("kiger-10t"))
    assert leak["kiger-10t"] > 2 * seed["boost_hose_leak"]
    assert leak["kiger-10t"] > leak["duster-13t"]


def test_priors_add_up():
    e = Engine(K, counts(kwid_10={"battery_weak": 5}))
    for v in K.variants:
        assert sum(e._priors(v, K.faults_for(v)).values()) == pytest.approx(0.97)


def test_a_found_fault_does_not_hide_a_danger(engine):
    """Two faults: the hose is confirmed, but it does not explain the brake pedal."""
    signs = {"symptoms": ["low_power", "whistle", "soft_brake_pedal"], "dtcs": ["P0299"]}
    d = engine.diagnose(obs(**signs, answers=[("boost_hose_oil", "yes")]))
    assert (d.status, d.candidates[0].fault_id) == ("diagnosed", "boost_hose_leak")
    assert [s.id for s in d.also_check] == ["soft_brake_pedal"]


def test_no_diagnosis_drops_a_danger_silently(engine):
    """Every pair of a harmless fault and a sign of danger, with honest answers."""
    checked = 0
    for variant in ("kwid-10", "kiger-ev"):
        dangers = [
            s.id
            for s in K.symptoms_for(variant)
            if engine.is_danger(variant, Sign(kind="symptom", id=s.id))
        ]
        for f in K.faults_for(variant):
            for danger in dangers:
                if f.severity == "stop" or danger in f.symptoms:
                    continue
                o = obs(variant, [max(f.symptoms, key=f.symptoms.get), danger], f.dtcs)
                while (d := engine.diagnose(o)).status == "ask":
                    yes = f.checks.get(d.next_check, 0) >= 0.5
                    o.answers.append(Answer(check_id=d.next_check, result="yes" if yes else "no"))
                if (
                    d.status == "diagnosed"
                    and danger not in K.faults[d.candidates[0].fault_id].symptoms
                ):
                    checked += 1
                    assert danger in [s.id for s in d.also_check], (f.id, danger)
    assert checked > 20


@pytest.mark.parametrize(
    ("sign", "look"),
    [("drove_through_water", "air_filter_wet"), ("oil_light", "oil_below_min")],
)
def test_the_engine_stays_off_until_it_is_safe(engine, sign, look):
    others = [s.id for s in K.symptoms_for("kiger-10t") if s.id != sign]
    for other in others:
        assert engine.diagnose(obs(symptoms=[sign, other])).next_check == look
        for result in ("yes", "skip"):
            o = obs(symptoms=[sign, other], answers=[(look, result)])
            while (check := engine.diagnose(o).next_check) is not None:
                assert not K.checks[check].runs_engine, (sign, other, check)
                o.answers.append(Answer(check_id=check, result="no"))
    free = obs(symptoms=[sign, "jerk_acceleration"], answers=[(look, "no")])
    assert engine.diagnose(free).next_check is not None
