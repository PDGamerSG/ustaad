"""What a service passport tells a buyer, worked out from the jobs in it."""

from typing import Literal

from pydantic import BaseModel

from ustaad.models import Case, Fault, Knowledge


class OdometerDrop(BaseModel):
    case_id: str
    before_km: int
    after_km: int


class Review(BaseModel):
    confirmed_repairs: int
    open_faults: list[str]
    """Faults whose last job did not fix them."""
    unexplained: int
    """Jobs that went to the hotline and have no later fault or repair."""
    odometer_drops: list[OdometerDrop]
    status: Literal["empty", "clear", "check"]


def review(cases: list[Case]) -> Review:
    """`cases` must be in time order."""
    last_outcome: dict[str, str] = {}
    drops, previous, unexplained = [], None, 0
    for c in cases:
        if c.fault_id:
            last_outcome[c.fault_id] = c.outcome
            unexplained = 0
        else:
            unexplained += 1
        if c.odometer_km is not None:
            if previous is not None and c.odometer_km < previous:
                drop = OdometerDrop(case_id=c.id, before_km=previous, after_km=c.odometer_km)
                drops.append(drop)
            previous = c.odometer_km
    open_faults = [f for f, outcome in last_outcome.items() if outcome != "fixed"]
    problem = bool(open_faults or drops or unexplained)
    return Review(
        confirmed_repairs=sum(c.outcome == "fixed" for c in cases),
        open_faults=open_faults,
        unexplained=unexplained,
        odometer_drops=drops,
        status="empty" if not cases else "check" if problem else "clear",
    )


def parts_of(k: Knowledge, fault: Fault) -> list[str]:
    return [k.parts[p].name for p in fault.repair.parts]
