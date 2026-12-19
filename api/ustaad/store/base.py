"""What the API needs from a graph store."""

from datetime import datetime
from typing import Protocol

from ustaad.models import (
    Booking,
    BookingStatus,
    Case,
    Evidence,
    Knowledge,
    Mechanic,
    Notice,
    Passport,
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

    def close(self) -> None: ...
