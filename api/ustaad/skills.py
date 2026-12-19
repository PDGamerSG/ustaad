"""What a mechanic has shown in real jobs.

Only facts: no score, no rank and no comparison with other people. A record like
that could be used against a person, and difficult jobs would be avoided.
"""

from datetime import datetime

from pydantic import BaseModel

from ustaad.models import Case, Knowledge


class SystemSkill(BaseModel):
    system: str
    fixed: int
    """Repairs that were confirmed as fixed."""
    done: list[str]
    """Faults that this person has fixed at least once."""
    open: list[str]
    """Faults of this system that are still new to this person."""


class Review(BaseModel):
    jobs: int
    fixed: int
    high_voltage_fixed: int
    since: datetime | None
    workshops: list[str]
    systems: list[SystemSkill]


def review(k: Knowledge, cases: list[Case]) -> Review:
    """`cases` must be in time order."""
    fixed = [c for c in cases if c.outcome == "fixed" and c.fault_id]
    done = {c.fault_id for c in fixed}
    systems = []
    for system in dict.fromkeys(f.system for f in k.faults.values()):
        faults = [f.id for f in k.faults.values() if f.system == system]
        count = sum(c.fault_id in faults for c in fixed)
        if count:
            systems.append(
                SystemSkill(
                    system=system,
                    fixed=count,
                    done=[f for f in faults if f in done],
                    open=[f for f in faults if f not in done],
                )
            )
    return Review(
        jobs=len(cases),
        fixed=len(fixed),
        high_voltage_fixed=sum(k.faults[c.fault_id].hv for c in fixed),
        since=cases[0].closed_at if cases else None,
        workshops=list(dict.fromkeys(c.workshop_id for c in cases)),
        systems=sorted(systems, key=lambda s: (-s.fixed, s.system)),
    )
