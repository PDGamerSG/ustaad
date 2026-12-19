"""Recalls: work that the manufacturer asks for on cars that may not show a fault yet.

A recall repair is stored apart from the jobs. It is preventive, so it must not teach the
engine that the fault is common, and it must not raise an alarm on the radar.

Ustaad stores no chassis number. A recall names a model and the months in which the cars
were built, and the person with the car compares.
"""

from typing import Literal

from ustaad.models import Recall, RecallResult, Severity

ORDER: list[Severity] = ["stop", "soon", "plan"]


def still_open(
    recalls: list[Recall],
    results: list[RecallResult],
    variant_id: str,
    passport_id: str | None = None,
) -> list[Recall]:
    """What is left to do on this car, the most serious first. Without a passport nobody
    knows what was done, so everything for the model counts."""
    settled = {r.recall_id for r in results if passport_id and r.passport_id == passport_id}
    found = [
        r
        for r in recalls
        if r.variant_id == variant_id and r.ended_at is None and r.id not in settled
    ]
    return sorted(found, key=lambda r: (ORDER.index(r.severity), r.created_at))


def worst(*levels: Severity | Literal["quiet", "new", "ok"]) -> str:
    """The most serious of several levels. Levels without a problem count least."""
    return min(levels, key=lambda s: ORDER.index(s) if s in ORDER else len(ORDER))
