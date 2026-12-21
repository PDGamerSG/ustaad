from datetime import UTC, datetime, timedelta

from ustaad.comebacks import COMEBACK_DAYS, came_back
from ustaad.insights import build
from ustaad.knowledge import load_seed
from ustaad.models import Case
from ustaad.store.memory import MemoryStore

K = load_seed()
NOW = datetime(2027, 1, 1, tzinfo=UTC)


def job(number: int, day: float, fault: str | None, *signs: str, **more) -> Case:
    return Case(
        **{
            "id": f"job-{number}",
            "variant_id": "kiger-10t",
            "workshop_id": "ws-tn-1",
            "fault_id": fault,
            "outcome": "fixed" if fault else "handover",
            "symptoms": [s for s in signs if s in K.symptoms],
            "dtcs": [s for s in signs if s in K.dtcs],
            "minutes": 20,
            "closed_at": NOW - timedelta(days=60) + timedelta(days=day),
            "passport_id": "car",
            **more,
        }
    )


def test_the_same_trouble_soon_after_means_that_it_was_not_fixed():
    first = job(1, 0, "spark_plug_worn", "jerk_acceleration", "rough_idle")
    assert came_back(K, [first]) == set()
    assert came_back(K, [first, job(2, 9, "ignition_coil_failed", "rough_idle")]) == {"job-1"}
    assert came_back(K, [first, job(2, 9, None, "jerk_acceleration")]) == {"job-1"}


def test_what_does_not_count_as_a_comeback():
    first = job(1, 0, "boost_hose_leak", "low_power", "soft_brake_pedal", "P0299")
    others = [
        job(2, 1, "brake_fluid_air", "soft_brake_pedal"),  # the second fault of the first visit
        job(3, 2, "ac_gas_low", "ac_not_cooling"),
        job(4, COMEBACK_DAYS + 1, "boost_hose_leak", "low_power"),  # much later
        job(5, 3, "boost_hose_leak", "low_power", passport_id="another car"),
        job(6, 3, "boost_hose_leak", "low_power", passport_id=None),
    ]
    assert came_back(K, [first, *others]) == set()


def test_a_repair_that_did_not_hold_does_not_teach():
    first = job(1, 0, "spark_plug_worn", "rough_idle")
    second = job(2, 5, "ignition_coil_failed", "rough_idle")
    store = MemoryStore([first])
    assert store.evidence().fault == {"spark_plug_worn": 1}
    store.add_cases([second])
    assert store.evidence().fault == {"ignition_coil_failed": 1}
    assert store.evidence().fault_symptom == {"ignition_coil_failed": {"rough_idle": 1}}


def test_the_console_counts_only_repairs_that_held():
    jobs = [job(1, 0, "spark_plug_worn", "rough_idle"), job(2, 5, "injector_clogged", "rough_idle")]
    result = build(K, jobs, NOW)
    assert (result.fixed_rate, result.came_back) == (0.5, 1)
