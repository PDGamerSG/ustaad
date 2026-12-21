"""Replay the fault radar on real history: python -m ustaad.backtest

Owner complaints to the US road safety agency (NHTSA) stand in for closed jobs, and recalls
for the faults that were worth finding. The radar runs every week with the same limits as in
the console and sees only what was filed before that day. A recall counts as found if the
radar raised an alarm for that model and vehicle system in the year before.

To see what chance gives, the dates of the recalls are drawn again at random.
"""

import json
import random
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from pathlib import Path
from typing import NamedTuple

from ustaad.insights import RECENT_DAYS, WINDOW_DAYS, rising
from ustaad.realworld import AREAS, DATA, TEST, TUNE, YEARS, fetch

RECALLS_URL = "https://api.nhtsa.gov/recalls/recallsByVehicle"
RECALLS = DATA.parent / "recalls"
LOOK_BACK = timedelta(days=365)

Group = tuple[str, str]
"""Model and vehicle system."""


class Event(NamedTuple):
    day: datetime
    group: Group


def _rows(folder: Path):
    for make, model in TUNE + TEST:
        for year in YEARS:
            path = folder / f"{make}_{model}_{year}.json"
            for row in json.loads(path.read_text())["results"] if path.exists() else []:
                yield model, row


def load_complaints(folder: Path = DATA) -> list[Event]:
    """One event for each system of a complaint. Systems outside the graph count as "other",
    because the radar compares each group with everything together."""
    found = {}
    for model, row in _rows(folder):
        areas = {area for name, area in AREAS.items() if name in row["components"]} or {"other"}
        day = datetime.strptime(row["dateComplaintFiled"], "%m/%d/%Y")
        found[row["odiNumber"]] = [Event(day, (model, area)) for area in sorted(areas)]
    return sorted(e for events in found.values() for e in events)


def load_recalls(folder: Path = RECALLS) -> dict[str, Event]:
    """Recalls of systems that the graph covers."""
    found = {}
    for model, row in _rows(folder):
        if area := AREAS.get(row["Component"].split(":")[0]):
            day = datetime.strptime(row["ReportReceivedDate"], "%d/%m/%Y")
            found[f"{row['NHTSACampaignNumber']} {model}"] = Event(day, (model, area))
    return found


def replay(events: list[Event], start: datetime) -> dict[Group, list[datetime]]:
    """Weeks with an alarm, for each group. An alarm that goes on counts once."""
    alarms: dict[Group, list[datetime]] = defaultdict(list)
    last_seen: dict[Group, datetime] = {}
    week = start
    while week <= events[-1].day:
        window = [e for e in events if week - timedelta(days=WINDOW_DAYS) <= e.day < week]
        split = week - timedelta(days=RECENT_DAYS)
        recent = Counter(e.group for e in window if e.day >= split)
        before = Counter(e.group for e in window if e.day < split)
        for group in rising(recent, before):
            if week - last_seen.get(group, datetime.min) > timedelta(days=RECENT_DAYS):
                alarms[group].append(week)
            last_seen[group] = week
        week += timedelta(days=7)
    return alarms


def found_early(alarms: dict[Group, list[datetime]], recall: Event) -> bool:
    return any(recall.day - LOOK_BACK <= a < recall.day for a in alarms.get(recall.group, []))


if __name__ == "__main__":
    fetch(TUNE + TEST)
    fetch(TUNE + TEST, RECALLS, RECALLS_URL)
    complaints = load_complaints()
    begin, end = datetime(2016, 1, 4), complaints[-1].day
    raised = replay(complaints, begin - LOOK_BACK)
    recalls = {i: r for i, r in load_recalls().items() if begin <= r.day <= end}
    hits = [i for i, r in recalls.items() if found_early(raised, r)]

    rng, days = random.Random(1), (end - begin).days
    chance = [
        sum(
            found_early(raised, Event(begin + timedelta(days=rng.randrange(days)), r.group))
            for r in recalls.values()
        )
        for _ in range(500)
    ]
    print(f"{len(complaints)} events, {sum(map(len, raised.values()))} alarms:")
    for group, weeks in sorted(raised.items()):
        print(f"  {' '.join(group):18}", ", ".join(w.date().isoformat() for w in weeks))
    print(f"Recalls with an alarm in the year before: {len(hits)} of {len(recalls)} {hits}")
    print(f"By chance: {sum(chance) / len(chance):.1f} on average, and as many or more in ", end="")
    print(f"{sum(c >= len(hits) for c in chance) / len(chance):.0%} of the draws")
