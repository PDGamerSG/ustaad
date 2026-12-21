"""What a service passport tells a buyer, worked out from the jobs in it."""

from typing import Literal

from pydantic import BaseModel

from ustaad.engine import Engine, Sign
from ustaad.models import Case, Evidence, Fault, Knowledge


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
    open_signs: list[Sign]
    """Signs of danger that were reported, and that no confirmed repair explains."""
    odometer_drops: list[OdometerDrop]
    status: Literal["empty", "clear", "check"]


def _explained(fault: Fault, sign: Sign) -> bool:
    return sign.id in fault.symptoms or sign.id in fault.dtcs


def review(k: Knowledge, cases: list[Case]) -> Review:
    """`cases` must be in time order."""
    last_outcome: dict[str, str] = {}
    drops, previous, unexplained = [], None, 0
    engine, signs = Engine(k, Evidence()), dict[str, Sign]()
    for c in cases:
        reported = [Sign(kind="symptom", id=s) for s in c.symptoms]
        reported += [Sign(kind="dtc", id=d) for d in c.dtcs]
        signs |= {s.id: s for s in reported if engine.is_danger(c.variant_id, s)}
        if c.fault_id and c.outcome == "fixed":
            fault = k.faults[c.fault_id]
            signs = {i: s for i, s in signs.items() if not _explained(fault, s)}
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
    # A fault that is still open, or a job at the hotline, already covers its own signs.
    covered = [k.faults[f] for f in open_faults]
    open_signs = [s for s in signs.values() if not any(_explained(f, s) for f in covered)]
    if unexplained:
        open_signs = []
    problem = bool(open_faults or drops or unexplained or open_signs)
    return Review(
        confirmed_repairs=sum(c.outcome == "fixed" for c in cases),
        open_faults=open_faults,
        unexplained=unexplained,
        open_signs=open_signs,
        odometer_drops=drops,
        status="empty" if not cases else "check" if problem else "clear",
    )


def parts_of(k: Knowledge, fault: Fault) -> list[str]:
    return [k.parts[p].name for p in fault.repair.parts]
