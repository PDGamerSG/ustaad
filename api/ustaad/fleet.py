"""The cars of one fleet: what each car has noticed about itself, until it is repaired.

A fleet sees the state of its cars. It does not get speed, place, driving style or who
drives, because those would turn a helper for the driver into a monitor.
"""

import re
from datetime import datetime, timedelta
from typing import Literal

from ustaad.engine import Answer, Observations
from ustaad.models import Case, FleetCar, Knowledge, Severity

Status = Severity | Literal["quiet", "new", "ok"]

ORDER: list[Status] = ["stop", "soon", "plan", "quiet", "new", "ok"]
"""What needs a person comes first."""

QUIET_AFTER = timedelta(days=3)
WRITE_EVERY = timedelta(minutes=1)
MAX_OTHER_CODES = 10
CODE = re.compile(r"[PCBU][0-9A-F]{4}")


def has_problem(car: FleetCar) -> bool:
    return bool(car.symptoms or car.dtcs or car.other_codes or "yes" in car.checks.values())


def cleared(car: FleetCar) -> FleetCar:
    empty = {"symptoms": [], "dtcs": [], "other_codes": [], "checks": {}}
    return car.model_copy(update={**empty, "since": None, "booking_id": None})


def after_repairs(k: Knowledge, car: FleetCar, jobs: list[Case]) -> FleetCar:
    """The car without the problems that a workshop has repaired since they began.

    A repair clears only what its fault explains. A new cabin filter says nothing about
    the brakes. Codes that the graph does not know stay until the fleet clears them.
    """
    done = [
        c
        for c in jobs
        if c.outcome == "fixed" and c.fault_id and car.since and c.closed_at > car.since
    ]
    if not done:
        return car
    faults = [k.faults[c.fault_id] for c in done]

    def left(found: list[str], links: str) -> list[str]:
        return [i for i in found if not any(i in getattr(f, links) for f in faults)]

    problems = left([c for c, r in car.checks.items() if r == "yes"], "checks")
    rest = car.model_copy(
        update={
            "symptoms": left(car.symptoms, "symptoms"),
            "dtcs": left(car.dtcs, "dtcs"),
            "checks": dict.fromkeys(problems, "yes"),
        }
    )
    if not has_problem(rest):
        return cleared(car)
    # An older job must not clear a problem that comes back after it.
    return rest.model_copy(update={"since": max(c.closed_at for c in done), "booking_id": None})


def report(
    car: FleetCar,
    symptoms: list[str],
    dtcs: list[str],
    other_codes: list[str],
    answers: list[Answer],
    now: datetime,
) -> FleetCar:
    """Add what the car sees now. A problem stays until it is repaired, because a car that
    has just started cannot show every problem again."""

    def merge(old: list[str], new: list[str]) -> list[str]:
        return list(dict.fromkeys([*old, *new]))

    found = {a.check_id: a.result for a in answers if a.result != "skip"}
    problems = {c: "yes" for c, r in [*car.checks.items(), *found.items()] if r == "yes"}
    codes = [c for c in other_codes if CODE.fullmatch(c)]
    new = car.model_copy(
        update={
            "symptoms": merge(car.symptoms, symptoms),
            "dtcs": merge(car.dtcs, dtcs),
            "other_codes": merge(car.other_codes, codes)[:MAX_OTHER_CODES],
            "checks": {**car.checks, **found, **problems},
            "seen_at": now,
        }
    )
    if new.since is None and has_problem(new):
        new.since = now
    return new


def worth_writing(old: FleetCar, new: FleetCar) -> bool:
    """A car reports each second. The graph only needs changes, and a sign of life."""
    if old.seen_at is None or new.seen_at - old.seen_at >= WRITE_EVERY:
        return True
    return old.model_copy(update={"seen_at": new.seen_at}) != new


def observations(car: FleetCar) -> Observations:
    return Observations(
        variant_id=car.variant_id,
        symptoms=car.symptoms,
        dtcs=car.dtcs,
        answers=[Answer(check_id=c, result=r, by_car=True) for c, r in car.checks.items()],
    )


def status_without_problem(car: FleetCar, now: datetime) -> Status:
    """An old "all is well" is not a good sign, so it does not count as one."""
    if car.seen_at is None:
        return "new"
    return "quiet" if now - car.seen_at > QUIET_AFTER else "ok"


EXAMPLES: list[dict] = [
    {"label": "Cab 01", "variant_id": "kwid-10", "minutes": 4},
    {
        "label": "Cab 02",
        "variant_id": "triber-10",
        "minutes": 12,
        "symptoms": ["overheating", "coolant_loss"],
        "dtcs": ["P0217"],
    },
    {
        "label": "Cab 03",
        "variant_id": "kwid-10",
        "minutes": 35,
        "dtcs": ["P0562"],
        "checks": {"charging_low": "yes"},
    },
    {
        "label": "Cab 04",
        "variant_id": "duster-13t",
        "minutes": 50,
        "symptoms": ["low_power"],
        "dtcs": ["P0299"],
    },
    {"label": "Cab 05", "variant_id": "kiger-10", "minutes": 95},
    {"label": "Cab 06", "variant_id": "triber-10", "minutes": 5 * 24 * 60},
    {"label": "Cab 07", "variant_id": "kiger-ev", "minutes": 2, "checks": {"ev_cell_spread": "no"}},
]
"""Made-up cars, so that the board can be tried without a fleet."""
