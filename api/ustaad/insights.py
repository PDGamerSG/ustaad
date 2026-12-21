"""Numbers for the manufacturer console, computed from closed cases."""

from collections import Counter, defaultdict
from collections.abc import Hashable
from datetime import datetime, timedelta
from math import comb
from typing import NamedTuple

from pydantic import BaseModel

from ustaad.comebacks import came_back
from ustaad.models import Case, Knowledge

WINDOW_DAYS = 84
RECENT_DAYS = 28
MIN_RECENT = 5
MIN_RATIO = 2.0
FALSE_ALARM_RATE = 0.01


class Week(BaseModel):
    start: datetime
    jobs: int
    fixed_rate: float | None


class Cluster(BaseModel):
    variant_id: str
    fault_id: str
    recent: int
    expected: float
    ratio: float
    p_value: float
    top_region: str
    top_region_share: float


class PartDemand(BaseModel):
    part_id: str
    total: int
    by_region: dict[str, int]


class FaultCount(BaseModel):
    fault_id: str
    count: int


class Insights(BaseModel):
    jobs: int
    demo_jobs: int
    fixed_rate: float
    """Closed as fixed, and the car did not come back with the same trouble."""
    came_back: int
    handover_rate: float
    average_minutes: float
    weeks: list[Week]
    clusters: list[Cluster]
    parts: list[PartDemand]
    top_faults: list[FaultCount]


def binomial_tail(observed: int, n: int, share: float) -> float:
    """P(X >= observed) for a Binomial(n, share) variable."""
    return sum(comb(n, i) * share**i * (1 - share) ** (n - i) for i in range(observed, n + 1))


class Rise(NamedTuple):
    recent: int
    expected: float
    ratio: float
    p_value: float


def rising(recent: Counter, before: Counter) -> dict[Hashable, Rise]:
    """Groups that grew far more than everything together.

    If nothing changed, each case falls in the recent window with the same chance as any
    other, so an exact binomial test applies. The limit is divided by the number of groups
    tested, because many are checked at once.
    """
    new, old = recent.total(), before.total()
    if not new or not old:
        return {}
    found = {}
    for group, count in recent.items():
        expected = (before[group] + 0.5) * new / old
        p = binomial_tail(count, count + before[group], new / (new + old))
        enough = count >= MIN_RECENT and count / expected >= MIN_RATIO
        if enough and p <= FALSE_ALARM_RATE / len(recent):
            found[group] = Rise(count, expected, count / expected, p)
    return found


def find_clusters(k: Knowledge, cases: list[Case], now: datetime) -> list[Cluster]:
    """Find faults that grow faster on one variant than the whole network does.

    The last four weeks are compared with the eight weeks before.
    """
    split = now - timedelta(days=RECENT_DAYS)
    known = [c for c in cases if c.fault_id]
    before = Counter((c.variant_id, c.fault_id) for c in known if c.closed_at < split)
    groups: dict[tuple[str, str], list[Case]] = defaultdict(list)
    for c in known:
        if c.closed_at >= split:
            groups[(c.variant_id, c.fault_id)].append(c)

    clusters = []
    risen = rising(Counter({pair: len(group) for pair, group in groups.items()}), before)
    for (variant_id, fault_id), rise in risen.items():
        group = groups[(variant_id, fault_id)]
        regions = Counter(k.workshops[c.workshop_id].region for c in group)
        region, count = regions.most_common(1)[0]
        clusters.append(
            Cluster(
                variant_id=variant_id,
                fault_id=fault_id,
                recent=rise.recent,
                expected=round(rise.expected, 1),
                ratio=round(rise.ratio, 1),
                p_value=rise.p_value,
                top_region=region,
                top_region_share=round(count / len(group), 2),
            )
        )
    return sorted(clusters, key=lambda c: c.p_value)


def build(k: Knowledge, cases: list[Case], now: datetime) -> Insights:
    """`cases` must cover the last WINDOW_DAYS days."""
    total = len(cases)
    failed = came_back(k, cases)
    held = [c for c in cases if c.outcome == "fixed" and c.id not in failed]
    held_ids = {c.id for c in held}

    weeks = []
    for n in range(WINDOW_DAYS // 7, 0, -1):
        start = now - timedelta(days=7 * n)
        week = [c for c in cases if start <= c.closed_at < start + timedelta(days=7)]
        rate = sum(c.id in held_ids for c in week) / len(week) if week else None
        weeks.append(Week(start=start, jobs=len(week), fixed_rate=rate and round(rate, 3)))

    demand: dict[str, Counter] = defaultdict(Counter)
    for c in cases:
        if c.fault_id:
            for part in k.faults[c.fault_id].repair.parts:
                demand[part][k.workshops[c.workshop_id].region] += 1
    parts = sorted(
        (PartDemand(part_id=p, total=n.total(), by_region=dict(n)) for p, n in demand.items()),
        key=lambda d: (-d.total, d.part_id),
    )
    faults = Counter(c.fault_id for c in cases if c.fault_id)
    return Insights(
        jobs=total,
        demo_jobs=sum(c.source == "demo" for c in cases),
        fixed_rate=round(len(held) / total, 3) if total else 0,
        came_back=len(failed),
        handover_rate=round(sum(c.outcome == "handover" for c in cases) / total, 3) if total else 0,
        average_minutes=round(sum(c.minutes for c in cases) / total, 1) if total else 0,
        weeks=weeks,
        clusters=find_clusters(k, cases, now),
        parts=parts[:10],
        top_faults=[FaultCount(fault_id=f, count=n) for f, n in faults.most_common(8)],
    )
