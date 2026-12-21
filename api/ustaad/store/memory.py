"""In-memory store. Used for tests and for running without Neo4j."""

from collections import Counter, defaultdict
from datetime import datetime
from threading import Lock

from ustaad.comebacks import came_back
from ustaad.knowledge import load_seed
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


def count_evidence(k: Knowledge, cases: list[Case]) -> Evidence:
    failed = came_back(k, cases)
    variant_fault: dict[str, Counter] = defaultdict(Counter)
    fault: Counter = Counter()
    fault_symptom: dict[str, Counter] = defaultdict(Counter)
    fault_dtc: dict[str, Counter] = defaultdict(Counter)
    for c in cases:
        if c.outcome != "fixed" or c.fault_id is None or c.id in failed:
            continue
        variant_fault[c.variant_id][c.fault_id] += 1
        fault[c.fault_id] += 1
        fault_symptom[c.fault_id].update(dict.fromkeys(c.symptoms, 1))
        fault_dtc[c.fault_id].update(dict.fromkeys(c.dtcs, 1))
    return Evidence(
        variant_fault=variant_fault,
        fault=fault,
        fault_symptom={f: n for f, n in fault_symptom.items() if n},
        fault_dtc={f: n for f, n in fault_dtc.items() if n},
    )


class MemoryStore:
    name = "memory"

    def __init__(self, cases: list[Case] | None = None) -> None:
        self._knowledge = load_seed()
        self._cases = {c.id: c for c in cases or []}
        self._passports: dict[str, Passport] = {}
        self._bookings: dict[str, Booking] = {}
        self._notices: dict[str, Notice] = {}
        self._recalls: dict[str, Recall] = {}
        self._recall_results: dict[tuple[str, str], RecallResult] = {}
        self._mechanics: dict[str, Mechanic] = {}
        self._fleets: dict[str, Fleet] = {}
        self._fleet_cars: dict[str, FleetCar] = {}
        self._evidence: Evidence | None = None
        self._lock = Lock()

    def knowledge(self) -> Knowledge:
        return self._knowledge

    def evidence(self) -> Evidence:
        with self._lock:
            if self._evidence is None:
                self._evidence = count_evidence(self._knowledge, list(self._cases.values()))
            return self._evidence

    def add_cases(self, cases: list[Case]) -> None:
        with self._lock:
            for c in cases:
                self._cases.setdefault(c.id, c)
            self._evidence = None

    def case(self, case_id: str) -> Case | None:
        return self._cases.get(case_id)

    def cases_since(self, since: datetime) -> list[Case]:
        with self._lock:
            return [c for c in self._cases.values() if c.closed_at >= since]

    def add_passport(self, passport: Passport) -> None:
        self._passports[passport.id] = passport

    def passport(self, passport_id: str) -> Passport | None:
        return self._passports.get(passport_id)

    def passport_cases(self, passport_id: str) -> list[Case]:
        with self._lock:
            cases = [c for c in self._cases.values() if c.passport_id == passport_id]
        return sorted(cases, key=lambda c: c.closed_at)

    def add_booking(self, booking: Booking) -> None:
        self._bookings[booking.id] = booking

    def booking(self, booking_id: str) -> Booking | None:
        return self._bookings.get(booking_id)

    def open_bookings(self, workshop_id: str, since: datetime) -> list[Booking]:
        found = [
            b
            for b in list(self._bookings.values())
            if b.workshop_id == workshop_id and b.status != "arrived" and b.created_at >= since
        ]
        return sorted(found, key=lambda b: b.created_at)

    def set_booking_status(self, booking_id: str, status: BookingStatus) -> None:
        with self._lock:
            booking = self._bookings[booking_id]
            self._bookings[booking_id] = booking.model_copy(update={"status": status})

    def add_notice(self, notice: Notice) -> None:
        self._notices[notice.id] = notice

    def notices(self) -> list[Notice]:
        return sorted(self._notices.values(), key=lambda n: n.created_at, reverse=True)

    def end_notice(self, notice_id: str, at: datetime) -> bool:
        with self._lock:
            notice = self._notices.get(notice_id)
            if notice is None or notice.ended_at is not None:
                return False
            self._notices[notice_id] = notice.model_copy(update={"ended_at": at})
            return True

    def add_recall(self, recall: Recall) -> None:
        self._recalls[recall.id] = recall

    def recalls(self) -> list[Recall]:
        return sorted(self._recalls.values(), key=lambda r: r.created_at, reverse=True)

    def end_recall(self, recall_id: str, at: datetime) -> bool:
        with self._lock:
            recall = self._recalls.get(recall_id)
            if recall is None or recall.ended_at is not None:
                return False
            self._recalls[recall_id] = recall.model_copy(update={"ended_at": at})
            return True

    def set_recall_result(self, result: RecallResult) -> None:
        with self._lock:
            self._recall_results[result.recall_id, result.passport_id] = result

    def recall_results(self, passport_ids: list[str]) -> list[RecallResult]:
        wanted = set(passport_ids)
        found = [r for r in list(self._recall_results.values()) if r.passport_id in wanted]
        return sorted(found, key=lambda r: (r.at, r.recall_id))

    def recall_counts(self) -> dict[str, dict[str, int]]:
        counts: dict[str, Counter] = defaultdict(Counter)
        for r in list(self._recall_results.values()):
            if not self._passports[r.passport_id].example:
                counts[r.recall_id][r.result] += 1
        return {recall: dict(n) for recall, n in counts.items()}

    def count_passports(self, variant_id: str) -> int:
        cars = list(self._passports.values())
        return sum(p.variant_id == variant_id and not p.example for p in cars)

    def add_mechanic(self, mechanic: Mechanic) -> None:
        self._mechanics[mechanic.id] = mechanic

    def mechanic(self, *, link: str) -> Mechanic | None:
        return next((m for m in self._mechanics.values() if m.link == link), None)

    def mechanics(self, workshop_id: str) -> list[Mechanic]:
        found = [m for m in self._mechanics.values() if workshop_id in m.workshops]
        return sorted(found, key=lambda m: (m.name, m.id))

    def set_member(self, mechanic_id: str, workshop_id: str, member: bool) -> None:
        with self._lock:
            mechanic = self._mechanics[mechanic_id]
            others = [w for w in mechanic.workshops if w != workshop_id]
            workshops = sorted([*others, workshop_id] if member else others)
            self._mechanics[mechanic_id] = mechanic.model_copy(update={"workshops": workshops})

    def mechanic_cases(self, mechanic_id: str) -> list[Case]:
        with self._lock:
            cases = [c for c in self._cases.values() if c.mechanic_id == mechanic_id]
        return sorted(cases, key=lambda c: c.closed_at)

    def forget_mechanic(self, mechanic_id: str) -> None:
        with self._lock:
            self._mechanics.pop(mechanic_id, None)
            for c in list(self._cases.values()):
                if c.mechanic_id == mechanic_id:
                    self._cases[c.id] = c.model_copy(update={"mechanic_id": None})

    def add_fleet(self, fleet: Fleet) -> None:
        self._fleets[fleet.id] = fleet

    def fleet(self, fleet_id: str) -> Fleet | None:
        return self._fleets.get(fleet_id)

    def forget_fleet(self, fleet_id: str) -> None:
        with self._lock:
            self._fleets.pop(fleet_id, None)
            for c in list(self._fleet_cars.values()):
                if c.fleet_id == fleet_id:
                    del self._fleet_cars[c.id]

    def add_fleet_car(self, car: FleetCar) -> None:
        with self._lock:
            self._fleet_cars[car.id] = car

    def fleet_car(self, *, key: str) -> FleetCar | None:
        return next((c for c in list(self._fleet_cars.values()) if c.key == key), None)

    def fleet_cars(self, fleet_id: str) -> list[FleetCar]:
        found = [c for c in list(self._fleet_cars.values()) if c.fleet_id == fleet_id]
        return sorted(found, key=lambda c: (c.label, c.id))

    def save_fleet_car(self, car: FleetCar) -> None:
        with self._lock:
            if car.id in self._fleet_cars:
                self._fleet_cars[car.id] = car

    def remove_fleet_car(self, car_id: str) -> None:
        with self._lock:
            self._fleet_cars.pop(car_id, None)

    def close(self) -> None:
        pass
