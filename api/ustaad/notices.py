"""Notices from the manufacturer, and whether they help."""

from datetime import datetime, timedelta

from pydantic import BaseModel

from ustaad.models import Case, Notice

BEFORE_DAYS = 28
SHOW_FROM = 0.12
"""A mechanic sees the notice once the fault is at least this likely."""


class Result(BaseModel):
    jobs_before: int
    fixed_before: int
    jobs_since: int
    fixed_since: int


def relevant(notices: list[Notice], variant_id: str, likely: dict[str, float]) -> list[Notice]:
    """Open notices for this car about a fault that is likely now. They never change a ranking."""
    return [
        n
        for n in notices
        if n.ended_at is None
        and n.variant_id == variant_id
        and likely.get(n.fault_id, 0) >= SHOW_FROM
    ]


def result(notice: Notice, cases: list[Case]) -> Result:
    """Repairs of this fault on this car in the weeks before the notice, and since."""
    start = notice.created_at - timedelta(days=BEFORE_DAYS)
    end = notice.ended_at or datetime.max.replace(tzinfo=notice.created_at.tzinfo)
    same = [c for c in cases if c.variant_id == notice.variant_id and c.fault_id == notice.fault_id]
    before = [c for c in same if start <= c.closed_at < notice.created_at]
    since = [c for c in same if notice.created_at <= c.closed_at <= end]
    return Result(
        jobs_before=len(before),
        fixed_before=sum(c.outcome == "fixed" for c in before),
        jobs_since=len(since),
        fixed_since=sum(c.outcome == "fixed" for c in since),
    )
