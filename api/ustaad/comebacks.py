"""Repairs that did not hold.

"Yes, fixed" is what a mechanic believes when the car leaves. The car itself tells more: if
it returns soon with a sign that the repaired fault explains, the repair was not the answer.
Such a job must not teach the graph.
"""

from collections import defaultdict
from datetime import timedelta

from ustaad.models import Case, Knowledge

COMEBACK_DAYS = 30


def came_back(k: Knowledge, cases: list[Case]) -> set[str]:
    """Ids of jobs that were closed as fixed, and were followed by the same trouble.

    Only a car with a service passport can be followed. A sign that the first fault does not
    explain belongs to a second fault, so it says nothing about the first repair.
    """
    by_car: dict[str, list[Case]] = defaultdict(list)
    for c in cases:
        if c.passport_id:
            by_car[c.passport_id].append(c)
    found = set()
    for jobs in by_car.values():
        for c in jobs:
            if c.outcome != "fixed" or c.fault_id is None:
                continue
            fault = k.faults[c.fault_id]
            own = {*c.symptoms, *c.dtcs} & {*fault.symptoms, *fault.dtcs}
            until = c.closed_at + timedelta(days=COMEBACK_DAYS)
            if any(
                c.closed_at < later.closed_at <= until and own & {*later.symptoms, *later.dtcs}
                for later in jobs
            ):
                found.add(c.id)
    return found
