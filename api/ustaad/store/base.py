"""What the API needs from a graph store."""

from datetime import datetime
from typing import Protocol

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


class Store(Protocol):
    name: str

    def knowledge(self) -> Knowledge: ...

    def evidence(self) -> Evidence: ...

    def add_cases(self, cases: list[Case]) -> None: ...

    def case(self, case_id: str) -> Case | None: ...

    def cases_since(self, since: datetime) -> list[Case]: ...

    def add_passport(self, passport: Passport) -> None: ...

    def passport(self, passport_id: str) -> Passport | None: ...

    def passport_cases(self, passport_id: str) -> list[Case]:
        """Oldest first."""
        ...

    def add_booking(self, booking: Booking) -> None: ...

    def booking(self, booking_id: str) -> Booking | None: ...

    def open_bookings(self, workshop_id: str, since: datetime) -> list[Booking]:
        """Bookings that have not arrived yet, oldest first."""
        ...

    def set_booking_status(self, booking_id: str, status: BookingStatus) -> None: ...

    def add_notice(self, notice: Notice) -> None: ...

    def notices(self) -> list[Notice]:
        """All notices, also ended ones, newest first."""
        ...

    def end_notice(self, notice_id: str, at: datetime) -> bool:
        """False if there is no such open notice."""
        ...

    def add_recall(self, recall: Recall) -> None: ...

    def recalls(self) -> list[Recall]:
        """All recalls, also ended ones, newest first."""
        ...

    def end_recall(self, recall_id: str, at: datetime) -> bool:
        """False if there is no such open recall."""
        ...

    def set_recall_result(self, result: RecallResult) -> None:
        """One result for each car and recall. A new one replaces the old one."""
        ...

    def recall_results(self, passport_ids: list[str]) -> list[RecallResult]:
        """Oldest first."""
        ...

    def recall_counts(self) -> dict[str, dict[str, int]]:
        """By recall id: how many cars have each result. Without example cars."""
        ...

    def count_passports(self, variant_id: str) -> int:
        """Cars of this variant that Ustaad knows. Without example cars."""
        ...

    def add_mechanic(self, mechanic: Mechanic) -> None: ...

    def mechanic(self, *, link: str) -> Mechanic | None: ...

    def mechanics(self, workshop_id: str) -> list[Mechanic]:
        """The people of one workshop, by name."""
        ...

    def set_member(self, mechanic_id: str, workshop_id: str, member: bool) -> None: ...

    def mechanic_cases(self, mechanic_id: str) -> list[Case]:
        """Oldest first."""
        ...

    def forget_mechanic(self, mechanic_id: str) -> None:
        """Delete the person. The jobs stay, without a name."""
        ...

    def add_fleet(self, fleet: Fleet) -> None: ...

    def fleet(self, fleet_id: str) -> Fleet | None: ...

    def forget_fleet(self, fleet_id: str) -> None:
        """Delete the fleet and its cars. The service passports stay with the cars."""
        ...

    def add_fleet_car(self, car: FleetCar) -> None: ...

    def fleet_car(self, *, key: str) -> FleetCar | None: ...

    def fleet_cars(self, fleet_id: str) -> list[FleetCar]:
        """By label."""
        ...

    def save_fleet_car(self, car: FleetCar) -> None:
        """Save the problems, the time and the booking of a car."""
        ...

    def remove_fleet_car(self, car_id: str) -> None: ...

    def close(self) -> None: ...
