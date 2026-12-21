"""Neo4j store. The graph holds both the repair knowledge and every closed case."""

import json
import time
from datetime import datetime
from hashlib import sha256

from neo4j import Driver, GraphDatabase, RoutingControl

from ustaad.comebacks import COMEBACK_DAYS
from ustaad.knowledge import validate
from ustaad.models import (
    Booking,
    BookingStatus,
    Case,
    Evidence,
    Fleet,
    FleetCar,
    Knowledge,
    Mechanic,
    Notice,
    Passport,
    Recall,
    RecallResult,
)

EVIDENCE_TTL_SECONDS = 60
BATCH = 500

CONSTRAINTS = [
    "CREATE CONSTRAINT IF NOT EXISTS FOR (n:Region) REQUIRE n.id IS UNIQUE",
    "CREATE CONSTRAINT IF NOT EXISTS FOR (n:Workshop) REQUIRE n.id IS UNIQUE",
    "CREATE CONSTRAINT IF NOT EXISTS FOR (n:Model) REQUIRE n.name IS UNIQUE",
    "CREATE CONSTRAINT IF NOT EXISTS FOR (n:Variant) REQUIRE n.id IS UNIQUE",
    "CREATE CONSTRAINT IF NOT EXISTS FOR (n:System) REQUIRE n.name IS UNIQUE",
    "CREATE CONSTRAINT IF NOT EXISTS FOR (n:Component) REQUIRE n.name IS UNIQUE",
    "CREATE CONSTRAINT IF NOT EXISTS FOR (n:Symptom) REQUIRE n.id IS UNIQUE",
    "CREATE CONSTRAINT IF NOT EXISTS FOR (n:FaultCode) REQUIRE n.code IS UNIQUE",
    "CREATE CONSTRAINT IF NOT EXISTS FOR (n:Check) REQUIRE n.id IS UNIQUE",
    "CREATE CONSTRAINT IF NOT EXISTS FOR (n:SafetyItem) REQUIRE n.id IS UNIQUE",
    "CREATE CONSTRAINT IF NOT EXISTS FOR (n:Part) REQUIRE n.id IS UNIQUE",
    "CREATE CONSTRAINT IF NOT EXISTS FOR (n:Fault) REQUIRE n.id IS UNIQUE",
    "CREATE CONSTRAINT IF NOT EXISTS FOR (n:Procedure) REQUIRE n.id IS UNIQUE",
    "CREATE CONSTRAINT IF NOT EXISTS FOR (n:Case) REQUIRE n.id IS UNIQUE",
    "CREATE CONSTRAINT IF NOT EXISTS FOR (n:Passport) REQUIRE n.id IS UNIQUE",
    "CREATE CONSTRAINT IF NOT EXISTS FOR (n:Booking) REQUIRE n.id IS UNIQUE",
    "CREATE CONSTRAINT IF NOT EXISTS FOR (n:Notice) REQUIRE n.id IS UNIQUE",
    "CREATE CONSTRAINT IF NOT EXISTS FOR (n:Recall) REQUIRE n.id IS UNIQUE",
    "CREATE CONSTRAINT IF NOT EXISTS FOR (n:Mechanic) REQUIRE n.id IS UNIQUE",
    "CREATE CONSTRAINT IF NOT EXISTS FOR (n:Mechanic) REQUIRE n.link IS UNIQUE",
    "CREATE CONSTRAINT IF NOT EXISTS FOR (n:Fleet) REQUIRE n.id IS UNIQUE",
    "CREATE CONSTRAINT IF NOT EXISTS FOR (n:FleetCar) REQUIRE n.id IS UNIQUE",
    "CREATE CONSTRAINT IF NOT EXISTS FOR (n:FleetCar) REQUIRE n.key IS UNIQUE",
    "CREATE INDEX case_closed_at IF NOT EXISTS FOR (n:Case) ON (n.closed_at)",
]

WRITE_CASES = """
UNWIND $rows AS row
MATCH (v:Variant {id: row.variant_id})
MATCH (w:Workshop {id: row.workshop_id})
MERGE (c:Case {id: row.id})
ON CREATE SET c.outcome = row.outcome, c.minutes = row.minutes,
              c.closed_at = row.closed_at, c.source = row.source,
              c.odometer_km = row.odometer_km
MERGE (c)-[:ON]->(v)
MERGE (c)-[:AT]->(w)
WITH c, row
CALL (c, row) {
  UNWIND row.symptoms AS sid
  MATCH (s:Symptom {id: sid})
  MERGE (c)-[:REPORTED]->(s)
}
CALL (c, row) {
  UNWIND row.dtcs AS code
  MATCH (d:FaultCode {code: code})
  MERGE (c)-[:LOGGED]->(d)
}
CALL (c, row) {
  MATCH (f:Fault {id: row.fault_id})
  MERGE (c)-[:RESOLVED_AS]->(f)
}
CALL (c, row) {
  MATCH (p:Passport {id: row.passport_id})
  MERGE (p)-[:HAS_JOB]->(c)
}
CALL (c, row) {
  MATCH (m:Mechanic {id: row.mechanic_id})
  MERGE (c)-[:DONE_BY]->(m)
}
"""


# Jobs that were closed as fixed and did not come back. The same rule as in comebacks.py.
HELD = f"""
MATCH (c:Case {{outcome: 'fixed'}})-[:RESOLVED_AS]->(f:Fault)
WHERE NOT EXISTS {{
  MATCH (c)<-[:HAS_JOB]-(:Passport)-[:HAS_JOB]->(later:Case)
  WHERE c.closed_at < later.closed_at <= c.closed_at + duration({{days: {COMEBACK_DAYS}}})
    AND EXISTS {{
      MATCH (c)-[:REPORTED|LOGGED]->(sign)<-[:REPORTED|LOGGED]-(later)
      WHERE EXISTS {{ (sign)-[:INDICATES]->(f) }}
    }}
}}
"""


def seed_version(k: Knowledge) -> str:
    return sha256(k.model_dump_json().encode()).hexdigest()[:16]


class Neo4jStore:
    name = "neo4j"

    def __init__(self, uri: str, username: str, password: str, database: str) -> None:
        self._driver: Driver = GraphDatabase.driver(uri, auth=(username, password))
        self._driver.verify_connectivity()
        self._db = database
        self._evidence: Evidence | None = None
        self._evidence_at = 0.0
        self._knowledge: Knowledge | None = None
        for statement in CONSTRAINTS:
            self._write(statement)

    def close(self) -> None:
        self._driver.close()

    def _read(self, query: str, **params) -> list[dict]:
        records, _, _ = self._driver.execute_query(
            query, parameters_=params, database_=self._db, routing_=RoutingControl.READ
        )
        return [r.data() for r in records]

    def _write(self, query: str, **params) -> None:
        self._driver.execute_query(query, parameters_=params, database_=self._db)

    # --- knowledge -------------------------------------------------------

    def has_seed(self, k: Knowledge) -> bool:
        """True if the graph holds exactly this version of the seed."""
        rows = self._read("MATCH (s:Seed) RETURN s.version AS version")
        return [r["version"] for r in rows] == [seed_version(k)]

    def has_cases(self) -> bool:
        return bool(self._read("MATCH (c:Case) RETURN c.id AS id LIMIT 1"))

    def load(self, k: Knowledge) -> None:
        """Write the seed knowledge. Safe to run again: it updates in place."""
        self._write(
            "UNWIND $rows AS row MERGE (n:Region {id: row.id}) SET n.name = row.name",
            rows=[r.model_dump() for r in k.regions.values()],
        )
        self._write(
            """UNWIND $rows AS row
            MATCH (r:Region {id: row.region})
            MERGE (n:Workshop {id: row.id}) SET n.name = row.name, n.kind = row.kind
            MERGE (n)-[:IN]->(r)""",
            rows=[w.model_dump() for w in k.workshops.values()],
        )
        self._write(
            """UNWIND $rows AS row
            MERGE (m:Model {name: row.model})
            MERGE (n:Variant {id: row.id})
            SET n.name = row.name, n.tags = row.tags, n.planned = row.planned
            MERGE (m)-[:HAS_VARIANT]->(n)""",
            rows=[v.model_dump() for v in k.variants.values()],
        )
        # Property values cannot be maps, so text by language is stored as JSON.
        self._write(
            "UNWIND $rows AS row MERGE (n:Symptom {id: row.id}) "
            "SET n.name = row.en, n.name_json = row.name, n.words_json = row.words, "
            "n.check_first = row.check_first",
            rows=[
                {
                    "id": s.id,
                    "en": s.name["en"],
                    "name": json.dumps(s.name, ensure_ascii=False),
                    "words": json.dumps(s.words, ensure_ascii=False),
                    "check_first": s.check_first,
                }
                for s in k.symptoms.values()
            ],
        )
        self._write(
            "UNWIND $rows AS row MERGE (n:FaultCode {code: row.code}) SET n.name = row.name",
            rows=[d.model_dump() for d in k.dtcs.values()],
        )
        self._write(
            "UNWIND $rows AS row MERGE (n:Check {id: row.id}) "
            "SET n.name = row.en, n.ask_json = row.ask, n.how = row.how, "
            "n.minutes = row.minutes, n.runs_engine = row.runs_engine",
            rows=[
                {
                    "id": c.id,
                    "en": c.ask["en"],
                    "ask": json.dumps(c.ask, ensure_ascii=False),
                    "how": c.how,
                    "minutes": c.minutes,
                    "runs_engine": c.runs_engine,
                }
                for c in k.checks.values()
            ],
        )
        self._write(
            "UNWIND $rows AS row MERGE (n:SafetyItem {id: row.id}) "
            "SET n.position = row.position, n.text_json = row.text",
            rows=[
                {"id": s.id, "position": i, "text": json.dumps(s.text, ensure_ascii=False)}
                for i, s in enumerate(k.safety.values())
            ],
        )
        self._write(
            "UNWIND $rows AS row MERGE (n:Part {id: row.id}) "
            "SET n.name = row.name, n.price = row.price, n.reman_price = row.reman_price",
            rows=[p.model_dump() for p in k.parts.values()],
        )
        self._load_faults(k)
        self._write("MERGE (s:Seed) SET s.version = $version", version=seed_version(k))
        self._knowledge = None

    def _load_faults(self, k: Knowledge) -> None:
        self._write(
            """UNWIND $rows AS row
            MERGE (f:Fault {id: row.id})
            SET f.name = row.en, f.name_json = row.name, f.owner = row.owner,
                f.applies = row.applies, f.severity = row.severity, f.rate = row.rate, f.hv = row.hv
            MERGE (y:System {name: row.system})
            MERGE (c:Component {name: row.component})
            MERGE (y)-[:HAS_COMPONENT]->(c)
            MERGE (f)-[:AFFECTS]->(c)
            MERGE (p:Procedure {id: row.id})
            SET p.minutes = row.minutes, p.tools = row.tools, p.steps = row.steps
            MERGE (f)-[:FIXED_BY]->(p)""",
            rows=[
                {
                    "id": f.id,
                    "en": f.name["en"],
                    "name": json.dumps(f.name, ensure_ascii=False),
                    "owner": f.owner,
                    "applies": f.applies,
                    "severity": f.severity,
                    "rate": f.rate,
                    "hv": f.hv,
                    "system": f.system,
                    "component": f.component,
                    "minutes": f.repair.minutes,
                    "tools": f.repair.tools,
                    "steps": f.repair.steps,
                }
                for f in k.faults.values()
            ],
        )
        # Rebuild the links so that a removed line in the seed also leaves the graph.
        self._write(
            """MATCH (f:Fault)
            OPTIONAL MATCH (f)-[r:CONFIRMED_BY|OCCURS_IN]->()
            DELETE r"""
        )
        self._write("MATCH ()-[r:INDICATES]->(:Fault) DELETE r")
        self._write("MATCH (:Procedure)-[r:REQUIRES]->(:Part) DELETE r")

        def links(attr: str) -> list[dict]:
            return [
                {"fault": f.id, "to": to, "p": p}
                for f in k.faults.values()
                for to, p in getattr(f, attr).items()
            ]

        self._write(
            """UNWIND $rows AS row
            MATCH (f:Fault {id: row.fault}) MATCH (s:Symptom {id: row.to})
            MERGE (s)-[r:INDICATES]->(f) SET r.p = row.p""",
            rows=links("symptoms"),
        )
        self._write(
            """UNWIND $rows AS row
            MATCH (f:Fault {id: row.fault}) MATCH (d:FaultCode {code: row.to})
            MERGE (d)-[r:INDICATES]->(f) SET r.p = row.p""",
            rows=links("dtcs"),
        )
        self._write(
            """UNWIND $rows AS row
            MATCH (f:Fault {id: row.fault}) MATCH (c:Check {id: row.to})
            MERGE (f)-[r:CONFIRMED_BY]->(c) SET r.p_yes = row.p""",
            rows=links("checks"),
        )
        self._write(
            "MATCH (f:Fault) MATCH (v:Variant) WHERE f.applies IN v.tags "
            "MERGE (f)-[:OCCURS_IN]->(v)"
        )
        self._write(
            """UNWIND $rows AS row
            MATCH (p:Procedure {id: row.fault}) MATCH (x:Part {id: row.part})
            MERGE (p)-[r:REQUIRES]->(x) SET r.position = row.position""",
            rows=[
                {"fault": f.id, "part": part, "position": i}
                for f in k.faults.values()
                for i, part in enumerate(f.repair.parts)
            ],
        )

    def knowledge(self) -> Knowledge:
        if self._knowledge is None:
            self._knowledge = self._read_knowledge()
        return self._knowledge

    def _read_knowledge(self) -> Knowledge:
        def rows(query: str, *json_fields: str, key: str = "id") -> dict[str, dict]:
            out = {}
            for row in self._read(query):
                for field in json_fields:
                    row[field] = json.loads(row[field])
                out[row[key]] = row
            return out

        faults = rows(
            """MATCH (f:Fault)-[:AFFECTS]->(c:Component)<-[:HAS_COMPONENT]-(y:System)
            MATCH (f)-[:FIXED_BY]->(p:Procedure)
            RETURN f.id AS id, f.name_json AS name, f.owner AS owner, y.name AS system,
                   c.name AS component, f.applies AS applies, f.severity AS severity,
                   f.rate AS rate, f.hv AS hv,
                   COLLECT { MATCH (s:Symptom)-[r:INDICATES]->(f) RETURN [s.id, r.p] } AS symptoms,
                   COLLECT { MATCH (d:FaultCode)-[r:INDICATES]->(f) RETURN [d.code, r.p] } AS dtcs,
                   COLLECT { MATCH (f)-[r:CONFIRMED_BY]->(k:Check) RETURN [k.id, r.p_yes] }
                     AS checks,
                   p.minutes AS minutes, p.tools AS tools, p.steps AS steps,
                   COLLECT { MATCH (p)-[r:REQUIRES]->(x:Part)
                             RETURN x.id ORDER BY r.position } AS parts
            ORDER BY id""",
            "name",
        )
        for f in faults.values():
            for field in ("symptoms", "dtcs", "checks"):
                f[field] = dict(f[field])
            f["repair"] = {key: f.pop(key) for key in ("minutes", "tools", "steps", "parts")}

        knowledge = Knowledge.model_validate(
            {
                "regions": rows("MATCH (n:Region) RETURN n.id AS id, n.name AS name ORDER BY name"),
                "workshops": rows(
                    "MATCH (n:Workshop)-[:IN]->(r:Region) RETURN n.id AS id, n.name AS name, "
                    "n.kind AS kind, r.id AS region ORDER BY name"
                ),
                "variants": rows(
                    "MATCH (m:Model)-[:HAS_VARIANT]->(n:Variant) RETURN n.id AS id, "
                    "m.name AS model, n.name AS name, n.tags AS tags, n.planned AS planned "
                    "ORDER BY planned, name"
                ),
                "symptoms": rows(
                    "MATCH (n:Symptom) RETURN n.id AS id, n.name_json AS name, "
                    "n.words_json AS words, n.check_first AS check_first ORDER BY n.name",
                    "name",
                    "words",
                ),
                "dtcs": rows(
                    "MATCH (n:FaultCode) RETURN n.code AS code, n.name AS name ORDER BY code",
                    key="code",
                ),
                "checks": rows(
                    "MATCH (n:Check) RETURN n.id AS id, n.ask_json AS ask, n.how AS how, "
                    "n.minutes AS minutes, coalesce(n.runs_engine, false) AS runs_engine "
                    "ORDER BY id",
                    "ask",
                ),
                "safety": rows(
                    "MATCH (n:SafetyItem) RETURN n.id AS id, n.text_json AS text "
                    "ORDER BY n.position",
                    "text",
                ),
                "parts": rows(
                    "MATCH (n:Part) RETURN n.id AS id, n.name AS name, n.price AS price, "
                    "n.reman_price AS reman_price ORDER BY name"
                ),
                "faults": faults,
            }
        )
        validate(knowledge)
        return knowledge

    # --- cases -----------------------------------------------------------

    def add_cases(self, cases: list[Case]) -> None:
        rows = [c.model_dump() for c in cases]
        for start in range(0, len(rows), BATCH):
            self._write(WRITE_CASES, rows=rows[start : start + BATCH])
        self._evidence = None

    def evidence(self) -> Evidence:
        """Counts over all repairs that held. Cached briefly, because every request needs them."""
        fresh = time.monotonic() - self._evidence_at < EVIDENCE_TTL_SECONDS
        if self._evidence is not None and fresh:
            return self._evidence

        fixed = HELD
        evidence = Evidence()
        for r in self._read(
            fixed + "MATCH (c)-[:ON]->(v:Variant) RETURN v.id AS a, f.id AS b, count(*) AS n"
        ):
            evidence.variant_fault.setdefault(r["a"], {})[r["b"]] = r["n"]
            evidence.fault[r["b"]] = evidence.fault.get(r["b"], 0) + r["n"]
        for r in self._read(
            fixed + "MATCH (c)-[:REPORTED]->(s:Symptom) RETURN f.id AS a, s.id AS b, count(*) AS n"
        ):
            evidence.fault_symptom.setdefault(r["a"], {})[r["b"]] = r["n"]
        for r in self._read(
            fixed + "MATCH (c)-[:LOGGED]->(d:FaultCode) RETURN f.id AS a, d.code AS b, "
            "count(*) AS n"
        ):
            evidence.fault_dtc.setdefault(r["a"], {})[r["b"]] = r["n"]
        self._evidence, self._evidence_at = evidence, time.monotonic()
        return evidence

    def _cases(self, match: str, **params) -> list[Case]:
        rows = self._read(
            match
            + """
            MATCH (c)-[:ON]->(v:Variant) MATCH (c)-[:AT]->(w:Workshop)
            OPTIONAL MATCH (c)-[:RESOLVED_AS]->(f:Fault)
            OPTIONAL MATCH (p:Passport)-[:HAS_JOB]->(c)
            OPTIONAL MATCH (c)-[:DONE_BY]->(m:Mechanic)
            RETURN c.id AS id, v.id AS variant_id, w.id AS workshop_id, f.id AS fault_id,
                   c.outcome AS outcome, c.minutes AS minutes, c.closed_at AS closed_at,
                   c.source AS source, c.odometer_km AS odometer_km, p.id AS passport_id,
                   m.id AS mechanic_id,
                   COLLECT { MATCH (c)-[:REPORTED]->(s:Symptom) RETURN s.id } AS symptoms,
                   COLLECT { MATCH (c)-[:LOGGED]->(d:FaultCode) RETURN d.code } AS dtcs
            ORDER BY closed_at""",
            **params,
        )
        return [Case(**{**r, "closed_at": r["closed_at"].to_native()}) for r in rows]

    def case(self, case_id: str) -> Case | None:
        found = self._cases("MATCH (c:Case {id: $id})", id=case_id)
        return found[0] if found else None

    def cases_since(self, since: datetime) -> list[Case]:
        return self._cases("MATCH (c:Case) WHERE c.closed_at >= $since", since=since)

    # --- passports -------------------------------------------------------

    def add_passport(self, passport: Passport) -> None:
        self._write(
            """MATCH (v:Variant {id: $variant_id})
            CREATE (p:Passport {id: $id, created_at: $created_at, example: $example})
            CREATE (p)-[:FOR]->(v)""",
            **passport.model_dump(),
        )

    def passport(self, passport_id: str) -> Passport | None:
        rows = self._read(
            "MATCH (p:Passport {id: $id})-[:FOR]->(v:Variant) "
            "RETURN p.id AS id, v.id AS variant_id, p.created_at AS created_at, "
            "coalesce(p.example, false) AS example",
            id=passport_id,
        )
        if not rows:
            return None
        return Passport(**{**rows[0], "created_at": rows[0]["created_at"].to_native()})

    def passport_cases(self, passport_id: str) -> list[Case]:
        return self._cases("MATCH (:Passport {id: $id})-[:HAS_JOB]->(c:Case)", id=passport_id)

    # --- bookings --------------------------------------------------------

    def add_booking(self, booking: Booking) -> None:
        row = booking.model_dump()
        row["checks"] = json.dumps(row["checks"])
        self._write(
            """MATCH (w:Workshop {id: $workshop_id}) MATCH (v:Variant {id: $variant_id})
            CREATE (b:Booking {id: $id, code: $code, status: $status, created_at: $created_at,
                               symptoms: $symptoms, dtcs: $dtcs, checks_json: $checks,
                               passport_id: $passport_id, recall_id: $recall_id})
            CREATE (b)-[:AT]->(w) CREATE (b)-[:FOR]->(v)""",
            **row,
        )

    def _bookings(self, match: str, **params) -> list[Booking]:
        rows = self._read(
            match
            + """
            MATCH (b)-[:AT]->(w:Workshop) MATCH (b)-[:FOR]->(v:Variant)
            RETURN b.id AS id, b.code AS code, w.id AS workshop_id, v.id AS variant_id,
                   b.symptoms AS symptoms, b.dtcs AS dtcs, b.checks_json AS checks,
                   b.passport_id AS passport_id, b.recall_id AS recall_id, b.status AS status,
                   b.created_at AS created_at
            ORDER BY created_at""",
            **params,
        )
        return [
            Booking(
                **{
                    **r,
                    "checks": json.loads(r["checks"]),
                    "created_at": r["created_at"].to_native(),
                }
            )
            for r in rows
        ]

    def booking(self, booking_id: str) -> Booking | None:
        found = self._bookings("MATCH (b:Booking {id: $id})", id=booking_id)
        return found[0] if found else None

    def open_bookings(self, workshop_id: str, since: datetime) -> list[Booking]:
        return self._bookings(
            "MATCH (b:Booking)-[:AT]->(:Workshop {id: $workshop}) "
            "WHERE b.status <> 'arrived' AND b.created_at >= $since",
            workshop=workshop_id,
            since=since,
        )

    def set_booking_status(self, booking_id: str, status: BookingStatus) -> None:
        self._write(
            "MATCH (b:Booking {id: $id}) SET b.status = $status", id=booking_id, status=status
        )

    # --- notices ---------------------------------------------------------

    def add_notice(self, notice: Notice) -> None:
        self._write(
            """MATCH (v:Variant {id: $variant_id}) MATCH (f:Fault {id: $fault_id})
            CREATE (n:Notice {id: $id, message_json: $message, created_at: $created_at})
            CREATE (n)-[:FOR]->(v) CREATE (n)-[:ABOUT]->(f)""",
            **{
                **notice.model_dump(exclude={"ended_at"}),
                "message": json.dumps(notice.message, ensure_ascii=False),
            },
        )

    def notices(self) -> list[Notice]:
        rows = self._read(
            """MATCH (v:Variant)<-[:FOR]-(n:Notice)-[:ABOUT]->(f:Fault)
            RETURN n.id AS id, v.id AS variant_id, f.id AS fault_id, n.message_json AS message,
                   n.created_at AS created_at, n.ended_at AS ended_at
            ORDER BY created_at DESC"""
        )
        return [
            Notice(
                **{
                    **r,
                    "message": json.loads(r["message"]),
                    "created_at": r["created_at"].to_native(),
                    "ended_at": r["ended_at"] and r["ended_at"].to_native(),
                }
            )
            for r in rows
        ]

    def end_notice(self, notice_id: str, at: datetime) -> bool:
        records, _, _ = self._driver.execute_query(
            "MATCH (n:Notice {id: $id}) WHERE n.ended_at IS NULL SET n.ended_at = $at "
            "RETURN n.id AS id",
            id=notice_id,
            at=at,
            database_=self._db,
        )
        return bool(records)

    # --- recalls ---------------------------------------------------------

    def add_recall(self, recall: Recall) -> None:
        self._write(
            """MATCH (v:Variant {id: $variant_id}) MATCH (f:Fault {id: $fault_id})
            CREATE (r:Recall {id: $id, severity: $severity, message_json: $message,
                              built_from: $built_from, built_to: $built_to,
                              created_at: $created_at})
            CREATE (r)-[:FOR]->(v) CREATE (r)-[:ABOUT]->(f)""",
            **{
                **recall.model_dump(exclude={"ended_at"}),
                "message": json.dumps(recall.message, ensure_ascii=False),
            },
        )

    def recalls(self) -> list[Recall]:
        rows = self._read(
            """MATCH (v:Variant)<-[:FOR]-(r:Recall)-[:ABOUT]->(f:Fault)
            RETURN r.id AS id, v.id AS variant_id, f.id AS fault_id, r.severity AS severity,
                   r.message_json AS message, r.built_from AS built_from, r.built_to AS built_to,
                   r.created_at AS created_at, r.ended_at AS ended_at
            ORDER BY created_at DESC"""
        )
        return [
            Recall(
                **{
                    **r,
                    "message": json.loads(r["message"]),
                    "created_at": r["created_at"].to_native(),
                    "ended_at": r["ended_at"] and r["ended_at"].to_native(),
                }
            )
            for r in rows
        ]

    def end_recall(self, recall_id: str, at: datetime) -> bool:
        records, _, _ = self._driver.execute_query(
            "MATCH (r:Recall {id: $id}) WHERE r.ended_at IS NULL SET r.ended_at = $at "
            "RETURN r.id AS id",
            id=recall_id,
            at=at,
            database_=self._db,
        )
        return bool(records)

    def set_recall_result(self, result: RecallResult) -> None:
        self._write(
            """MATCH (p:Passport {id: $passport_id}) MATCH (r:Recall {id: $recall_id})
            MERGE (p)-[s:SETTLED]->(r)
            SET s.result = $result, s.workshop_id = $workshop_id, s.at = $at""",
            **result.model_dump(),
        )

    def recall_results(self, passport_ids: list[str]) -> list[RecallResult]:
        rows = self._read(
            """MATCH (p:Passport)-[s:SETTLED]->(r:Recall) WHERE p.id IN $ids
            RETURN r.id AS recall_id, p.id AS passport_id, s.workshop_id AS workshop_id,
                   s.result AS result, s.at AS at
            ORDER BY at, recall_id""",
            ids=passport_ids,
        )
        return [RecallResult(**{**r, "at": r["at"].to_native()}) for r in rows]

    def recall_counts(self) -> dict[str, dict[str, int]]:
        rows = self._read(
            """MATCH (p:Passport)-[s:SETTLED]->(r:Recall) WHERE NOT coalesce(p.example, false)
            RETURN r.id AS id, s.result AS result, count(*) AS n"""
        )
        counts: dict[str, dict[str, int]] = {}
        for r in rows:
            counts.setdefault(r["id"], {})[r["result"]] = r["n"]
        return counts

    def count_passports(self, variant_id: str) -> int:
        [row] = self._read(
            """MATCH (p:Passport)-[:FOR]->(:Variant {id: $id})
            WHERE NOT coalesce(p.example, false) RETURN count(p) AS n""",
            id=variant_id,
        )
        return row["n"]

    # --- mechanics -------------------------------------------------------

    def add_mechanic(self, mechanic: Mechanic) -> None:
        self._write(
            """CREATE (m:Mechanic {id: $id, link: $link, name: $name, created_at: $created_at})
            WITH m UNWIND $workshops AS workshop
            MATCH (w:Workshop {id: workshop})
            CREATE (m)-[:WORKS_AT]->(w)""",
            **mechanic.model_dump(),
        )

    def _mechanics(self, match: str, **params) -> list[Mechanic]:
        rows = self._read(
            match
            + """
            RETURN m.id AS id, m.link AS link, m.name AS name, m.created_at AS created_at,
                   COLLECT { MATCH (m)-[:WORKS_AT]->(w:Workshop)
                             RETURN w.id ORDER BY w.id } AS workshops
            ORDER BY name, id""",
            **params,
        )
        return [Mechanic(**{**r, "created_at": r["created_at"].to_native()}) for r in rows]

    def mechanic(self, *, link: str) -> Mechanic | None:
        found = self._mechanics("MATCH (m:Mechanic {link: $link})", link=link)
        return found[0] if found else None

    def mechanics(self, workshop_id: str) -> list[Mechanic]:
        return self._mechanics(
            "MATCH (m:Mechanic)-[:WORKS_AT]->(:Workshop {id: $workshop})", workshop=workshop_id
        )

    def set_member(self, mechanic_id: str, workshop_id: str, member: bool) -> None:
        find = "MATCH (m:Mechanic {id: $id}) MATCH (w:Workshop {id: $workshop}) "
        change = "MERGE (m)-[:WORKS_AT]->(w)" if member else "MATCH (m)-[r:WORKS_AT]->(w) DELETE r"
        self._write(find + change, id=mechanic_id, workshop=workshop_id)

    def mechanic_cases(self, mechanic_id: str) -> list[Case]:
        return self._cases("MATCH (c:Case)-[:DONE_BY]->(:Mechanic {id: $id})", id=mechanic_id)

    def forget_mechanic(self, mechanic_id: str) -> None:
        self._write("MATCH (m:Mechanic {id: $id}) DETACH DELETE m", id=mechanic_id)

    # --- fleets ----------------------------------------------------------

    def add_fleet(self, fleet: Fleet) -> None:
        self._write(
            "CREATE (:Fleet {id: $id, name: $name, example: $example, created_at: $created_at})",
            **fleet.model_dump(),
        )

    def fleet(self, fleet_id: str) -> Fleet | None:
        rows = self._read(
            "MATCH (n:Fleet {id: $id}) RETURN n.id AS id, n.name AS name, n.example AS example, "
            "n.created_at AS created_at",
            id=fleet_id,
        )
        if not rows:
            return None
        return Fleet(**{**rows[0], "created_at": rows[0]["created_at"].to_native()})

    def forget_fleet(self, fleet_id: str) -> None:
        self._write(
            "MATCH (n:Fleet {id: $id}) OPTIONAL MATCH (n)-[:HAS_CAR]->(c:FleetCar) "
            "DETACH DELETE n, c",
            id=fleet_id,
        )

    def add_fleet_car(self, car: FleetCar) -> None:
        self._write(
            """MATCH (n:Fleet {id: $fleet_id}) MATCH (v:Variant {id: $variant_id})
            MATCH (p:Passport {id: $passport_id})
            CREATE (n)-[:HAS_CAR]->(c:FleetCar {id: $id, key: $key, label: $label})
            CREATE (c)-[:FOR]->(v) CREATE (c)-[:HAS_PASSPORT]->(p)""",
            **car.model_dump(),
        )
        self.save_fleet_car(car)

    def save_fleet_car(self, car: FleetCar) -> None:
        self._write(
            """MATCH (c:FleetCar {id: $id})
            SET c.symptoms = $symptoms, c.dtcs = $dtcs, c.other_codes = $other_codes,
                c.checks_json = $checks, c.since = $since, c.seen_at = $seen_at,
                c.booking_id = $booking_id""",
            **{**car.model_dump(), "checks": json.dumps(car.checks)},
        )

    def _fleet_cars(self, match: str, **params) -> list[FleetCar]:
        rows = self._read(
            match
            + """
            MATCH (c)-[:FOR]->(v:Variant) MATCH (c)-[:HAS_PASSPORT]->(p:Passport)
            RETURN c.id AS id, c.key AS key, n.id AS fleet_id, c.label AS label,
                   v.id AS variant_id, p.id AS passport_id, c.symptoms AS symptoms,
                   c.dtcs AS dtcs, c.other_codes AS other_codes, c.checks_json AS checks,
                   c.since AS since, c.seen_at AS seen_at, c.booking_id AS booking_id
            ORDER BY label, id""",
            **params,
        )
        return [
            FleetCar(
                **{
                    **r,
                    "checks": json.loads(r["checks"]),
                    "since": r["since"] and r["since"].to_native(),
                    "seen_at": r["seen_at"] and r["seen_at"].to_native(),
                }
            )
            for r in rows
        ]

    def fleet_car(self, *, key: str) -> FleetCar | None:
        found = self._fleet_cars("MATCH (n:Fleet)-[:HAS_CAR]->(c:FleetCar {key: $key})", key=key)
        return found[0] if found else None

    def fleet_cars(self, fleet_id: str) -> list[FleetCar]:
        return self._fleet_cars("MATCH (n:Fleet {id: $id})-[:HAS_CAR]->(c:FleetCar)", id=fleet_id)

    def remove_fleet_car(self, car_id: str) -> None:
        self._write("MATCH (c:FleetCar {id: $id}) DETACH DELETE c", id=car_id)
