"""Runs only when TEST_NEO4J_URI points at an empty, throwaway database."""

import os
from datetime import UTC, datetime, timedelta

import pytest

from ustaad.demo_cases import generate
from ustaad.knowledge import load_seed
from ustaad.models import Case, Passport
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
