"""Runs only when TEST_NEO4J_URI points at an empty, throwaway database."""

import os
from datetime import UTC, datetime, timedelta

import pytest

from ustaad.demo_cases import generate
from ustaad.knowledge import load_seed
from ustaad.models import (
    Booking,
    Case,
    Fleet,
    FleetCar,
    Mechanic,
    Notice,
    Passport,
    Recall,
    RecallResult,
)
from ustaad.store.memory import MemoryStore
from ustaad.store.neo4j import Neo4jStore

URI = os.getenv("TEST_NEO4J_URI")
pytestmark = pytest.mark.skipif(not URI, reason="TEST_NEO4J_URI is not set")


@pytest.fixture(scope="module")
def graph():
    store = Neo4jStore(URI, "neo4j", os.getenv("TEST_NEO4J_PASSWORD", ""), "neo4j")
    if store.has_cases():
        pytest.fail("these tests need an empty database, start a new container")
    store.load(load_seed())
    yield store
    store.close()


def test_knowledge_round_trip(graph):
    seed, read = load_seed(), graph.knowledge()
    assert read.faults == seed.faults
    assert read.symptoms == seed.symptoms
    assert read.checks == seed.checks
    assert read.parts == seed.parts
    assert read.workshops == seed.workshops


def test_a_changed_seed_is_noticed(graph):
    seed = load_seed()
    assert graph.has_seed(seed)
    seed.faults["brake_disc_warped"].rate = 99
    assert not graph.has_seed(seed)


def test_same_answers_as_the_memory_store(graph):
    now = datetime.now(UTC)
    cases = generate(graph.knowledge(), now)[-200:]
    graph.add_cases(cases)
    graph.add_cases(cases)  # writing twice must not double the counts
    memory = MemoryStore(cases)
    assert graph.evidence() == memory.evidence()

    since = now - timedelta(days=28)

    def key(c):
        return (c.id, c.fault_id, c.outcome, sorted(c.symptoms), sorted(c.dtcs))

    assert sorted(map(key, graph.cases_since(since))) == sorted(map(key, memory.cases_since(since)))


def test_passports_match_the_memory_store(graph):
    now = datetime.now(UTC)
    passport = Passport(id="test-passport", variant_id="kwid-10", created_at=now)
    memory = MemoryStore()
    for store in (graph, memory):
        assert store.passport(passport.id) is None
        store.add_passport(passport)
        store.add_cases(
            [
                Case(
                    id=f"passport-job-{day}",
                    variant_id="kwid-10",
                    workshop_id="ws-tn-1",
                    fault_id="battery_weak",
                    outcome="fixed",
                    minutes=20,
                    closed_at=now - timedelta(days=day),
                    odometer_km=10_000 - day,
                    passport_id=passport.id,
                )
                for day in (1, 5)
            ]
        )
    assert graph.passport(passport.id) == memory.passport(passport.id) == passport
    assert graph.passport_cases(passport.id) == memory.passport_cases(passport.id)
    assert [c.odometer_km for c in graph.passport_cases(passport.id)] == [9_995, 9_999]


def test_repairs_that_came_back_match_the_memory_store(graph):
    now = datetime.now(UTC)
    before, memory = graph.evidence(), MemoryStore()
    visits = {
        "back-1": [("spark_plug_worn", 9, "rough_idle"), ("ignition_coil_failed", 2, "rough_idle")],
        "back-2": [("boost_hose_leak", 9, "soft_brake_pedal"), ("brake_fluid_air", 8, "whistle")],
        "back-3": [("spark_plug_worn", 50, "rough_idle"), ("spark_plug_worn", 2, "rough_idle")],
    }
    for store in (graph, memory):
        for car, jobs in visits.items():
            store.add_passport(Passport(id=car, variant_id="kiger-10t", created_at=now))
            store.add_cases(
                [
                    Case(
                        id=f"{car}-{day}",
                        variant_id="kiger-10t",
                        workshop_id="ws-tn-1",
                        symptoms=[sign],
                        fault_id=fault,
                        outcome="fixed",
                        minutes=20,
                        closed_at=now - timedelta(days=day),
                        passport_id=car,
                    )
                    for fault, day, sign in jobs
                ]
            )
    expected = memory.evidence().fault
    assert expected == {
        "ignition_coil_failed": 1,
        "boost_hose_leak": 1,
        "brake_fluid_air": 1,
        "spark_plug_worn": 2,
    }
    after = graph.evidence().fault
    assert {f: n - before.fault.get(f, 0) for f, n in after.items() if f in expected} == expected


def test_bookings_match_the_memory_store(graph):
    now = datetime.now(UTC)
    memory = MemoryStore()
    for store in (graph, memory):
        for i, workshop in enumerate(["ws-tn-1", "ws-tn-1", "ws-mh-1"]):
            store.add_booking(
                Booking(
                    id=f"booking-{i}",
                    code=f"AAA{i}",
                    workshop_id=workshop,
                    variant_id="kwid-10",
                    symptoms=["overheating"],
                    checks={"fan_runs": "yes"},
                    created_at=now - timedelta(hours=i),
                )
            )
        store.set_booking_status("booking-0", "part_ready")
    since = now - timedelta(days=1)
    assert graph.open_bookings("ws-tn-1", since) == memory.open_bookings("ws-tn-1", since)
    assert [b.id for b in graph.open_bookings("ws-tn-1", since)] == ["booking-1", "booking-0"]
    graph.set_booking_status("booking-1", "arrived")
    assert len(graph.open_bookings("ws-tn-1", since)) == 1
    assert graph.booking("nope") is None


def test_notices_match_the_memory_store(graph):
    now = datetime.now(UTC)
    memory = MemoryStore()
    for store in (graph, memory):
        for i in range(2):
            store.add_notice(
                Notice(
                    id=f"notice-{i}",
                    variant_id="kiger-10t",
                    fault_id="boost_hose_leak",
                    message={"en": "Check the clamp.", "ta": "கிளாம்பைப் பாருங்கள்."},
                    created_at=now - timedelta(days=i),
                )
            )
        assert store.end_notice("notice-1", now)
        assert not store.end_notice("notice-1", now)
        assert not store.end_notice("nope", now)
    assert graph.notices() == memory.notices()
    assert [n.ended_at for n in graph.notices()] == [None, now]


def test_mechanics_match_the_memory_store(graph):
    now = datetime.now(UTC)
    memory = MemoryStore()
    for store in (graph, memory):
        for i, name in enumerate(["Selvi", "Arjun"]):
            store.add_mechanic(
                Mechanic(
                    id=f"person-{i}",
                    link=f"link-{i}",
                    name=name,
                    workshops=["ws-tn-1"],
                    created_at=now,
                )
            )
        store.add_cases(
            [
                Case(
                    id="mechanic-job",
                    variant_id="kwid-10",
                    workshop_id="ws-tn-1",
                    fault_id="battery_weak",
                    outcome="fixed",
                    minutes=20,
                    closed_at=now,
                    mechanic_id="person-0",
                )
            ]
        )
        store.set_member("person-0", "ws-mh-1", True)
        store.set_member("person-0", "ws-mh-1", True)
        store.set_member("person-1", "ws-tn-1", False)
    assert graph.mechanic(link="link-0") == memory.mechanic(link="link-0")
    assert graph.mechanic(link="link-0").workshops == ["ws-mh-1", "ws-tn-1"]
    assert graph.mechanics("ws-tn-1") == memory.mechanics("ws-tn-1")
    assert graph.mechanic_cases("person-0") == memory.mechanic_cases("person-0")
    for store in (graph, memory):
        store.forget_mechanic("person-0")
        assert store.mechanic(link="link-0") is None
        assert store.case("mechanic-job").mechanic_id is None


def test_fleets_match_the_memory_store(graph):
    now = datetime.now(UTC)
    memory = MemoryStore()
    fleet = Fleet(id="fleet", name="City Cabs", created_at=now)
    for store in (graph, memory):
        store.add_fleet(fleet)
        for i in (2, 1):
            passport = Passport(id=f"fleet-pass-{i}", variant_id="kwid-10", created_at=now)
            store.add_passport(passport)
            car = FleetCar(
                id=f"car-{i}",
                key=f"key-{i}",
                fleet_id="fleet",
                label=f"Cab {i}",
                variant_id="kwid-10",
                passport_id=passport.id,
            )
            store.add_fleet_car(car)
        store.save_fleet_car(
            car.model_copy(
                update={
                    "symptoms": ["overheating"],
                    "checks": {"charging_low": "yes"},
                    "since": now,
                    "seen_at": now,
                    "booking_id": "b",
                }
            )
        )
    assert graph.fleet("fleet") == memory.fleet("fleet") == fleet
    assert graph.fleet_cars("fleet") == memory.fleet_cars("fleet")
    assert graph.fleet_car(key="key-1") == memory.fleet_car(key="key-1")
    assert graph.fleet_car(key="key-1").checks == {"charging_low": "yes"}
    for store in (graph, memory):
        store.remove_fleet_car("car-2")
        assert [c.id for c in store.fleet_cars("fleet")] == ["car-1"]
        store.forget_fleet("fleet")
        assert store.fleet("fleet") is None and store.fleet_car(key="key-1") is None
        assert store.passport("fleet-pass-1") is not None


def test_recalls_match_the_memory_store(graph):
    now = datetime.now(UTC)
    memory = MemoryStore()
    for store in (graph, memory):
        for i, example in enumerate([False, False, True]):
            store.add_passport(
                Passport(
                    id=f"recall-pass-{i}",
                    variant_id="kiger-ev",
                    created_at=now,
                    example=example,
                )
            )
        for i in (1, 2):
            store.add_recall(
                Recall(
                    id=f"recall-{i}",
                    variant_id="kiger-ev",
                    fault_id="battery_weak",
                    severity="soon",
                    message={"en": "Check it.", "hi": "जाँचिए।"},
                    built_from="2026-03" if i == 1 else None,
                    created_at=now + timedelta(minutes=i),
                )
            )
        for i, result in [(0, "not_affected"), (0, "done"), (1, "done"), (2, "done")]:
            store.set_recall_result(
                RecallResult(
                    recall_id="recall-1",
                    passport_id=f"recall-pass-{i}",
                    workshop_id="ws-tn-1",
                    result=result,
                    at=now + timedelta(minutes=i),
                )
            )
        assert store.end_recall("recall-2", now)
        assert not store.end_recall("recall-2", now)
        assert store.recall_counts() == {"recall-1": {"done": 2}}
        assert store.count_passports("kiger-ev") == 2
    assert graph.recalls() == memory.recalls()
    ids = ["recall-pass-0", "recall-pass-2"]
    assert graph.recall_results(ids) == memory.recall_results(ids)
    assert graph.passport("recall-pass-2") == memory.passport("recall-pass-2")
    assert len(graph.recall_results(ids)) == 2
