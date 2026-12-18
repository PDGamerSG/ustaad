"""What the API needs from a graph store."""

from datetime import datetime
from typing import Protocol

from ustaad.models import Case, Evidence, Knowledge


class Store(Protocol):
    name: str

    def knowledge(self) -> Knowledge: ...

    def evidence(self) -> Evidence: ...

    def add_cases(self, cases: list[Case]) -> None: ...

    def cases_since(self, since: datetime) -> list[Case]: ...

    def close(self) -> None: ...
