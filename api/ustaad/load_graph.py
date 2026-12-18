"""Write the seed knowledge into Neo4j: python -m ustaad.load_graph"""

from ustaad.config import get_settings
from ustaad.knowledge import load_seed
from ustaad.store.neo4j import Neo4jStore


def main() -> None:
    s = get_settings()
    if not s.neo4j_uri:
        raise SystemExit("Set NEO4J_URI, NEO4J_USERNAME and NEO4J_PASSWORD first.")
    store = Neo4jStore(s.neo4j_uri, s.neo4j_username, s.neo4j_password, s.neo4j_database)
    try:
        store.load(load_seed())
        k = store.knowledge()
        print(f"Loaded {len(k.faults)} faults, {len(k.symptoms)} symptoms, {len(k.checks)} checks.")
    finally:
        store.close()


if __name__ == "__main__":
    main()
