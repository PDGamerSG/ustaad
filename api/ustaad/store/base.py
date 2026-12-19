"""What the API needs from a graph store."""

from datetime import datetime
from typing import Protocol

from ustaad.models import Case, Evidence, Knowledge, Passport


class Store(Protocol):
    name: str

    def knowledge(self) -> Knowledge: ...

    def evidence(self) -> Evidence: ...

    def add_cases(self, cases: list[Case]) -> None: ...

    def cases_since(self, since: datetime) -> list[Case]: ...

    def add_passport(self, passport: Passport) -> None: ...

    def passport(self, passport_id: str) -> Passport | None: ...

    def passport_cases(self, passport_id: str) -> list[Case]:
        """Oldest first."""
        ...

    def close(self) -> None: ...
