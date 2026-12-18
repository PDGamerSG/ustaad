"""Choose and prepare the store for the current settings."""

from datetime import UTC, datetime

from ustaad.config import Settings
from ustaad.demo_cases import generate
from ustaad.knowledge import load_seed
from ustaad.store.base import Store
from ustaad.store.memory import MemoryStore
from ustaad.store.neo4j import Neo4jStore


def open_store(settings: Settings) -> Store:
    now = datetime.now(UTC)
    if not settings.neo4j_uri:
        store = MemoryStore()
        if settings.demo_cases:
            store.add_cases(generate(store.knowledge(), now))
        return store

    graph = Neo4jStore(
        settings.neo4j_uri,
        settings.neo4j_username,
        settings.neo4j_password,
        settings.neo4j_database,
    )
    seed = load_seed()
    if not graph.has_seed(seed):
        graph.load(seed)
    if settings.demo_cases and not graph.has_cases():
        graph.add_cases(generate(graph.knowledge(), now))
    return graph
