"""Test the first step of a diagnosis on real complaints: python -m ustaad.realworld

The simulation in `evaluate` makes its cars from the same graph that diagnoses them.
Here the text comes from car owners who wrote to the US road safety agency (NHTSA), and
the right answer is the vehicle system that is filed with the complaint. Neither
knows anything about Ustaad.

What this tests: from words alone, with no key and no network model, does Ustaad look
at the right system, and does it stay quiet when a complaint is outside its graph?
What it does not test: checks by hand, the final fault, Indian languages or Renault cars.

The words were tuned on the TUNE cars only. The TEST cars are other models.
"""

import json
import random
import re
import sys
import time
from collections import Counter, defaultdict
from math import log
from pathlib import Path

import httpx
from pydantic import BaseModel

from ustaad.engine import UNKNOWN, Engine, Observations
from ustaad.knowledge import load_seed
from ustaad.language import find_dtcs, match_symptoms
from ustaad.models import Evidence, Knowledge

URL = "https://api.nhtsa.gov/complaints/complaintsByVehicle"
DATA = Path(__file__).parents[1] / "data" / "nhtsa"
YEARS = range(2014, 2023)

# Small cars and small SUVs, close in size to what Renault sells in India.
TUNE = [
    ("nissan", "versa"),
    ("nissan", "sentra"),
    ("kia", "rio"),
    ("honda", "fit"),
    ("ford", "fiesta"),
    ("chevrolet", "spark"),
    ("hyundai", "accent"),
]
TEST = [
    ("nissan", "kicks"),
    ("nissan", "rogue"),
    ("mitsubishi", "mirage"),
    ("hyundai", "venue"),
    ("toyota", "yaris"),
    ("chevrolet", "trax"),
    ("ford", "ecosport"),
]

# Vehicle systems of the agency, and the systems of the graph that they stand for.
AREAS = {
    "ENGINE": "engine",
    "ENGINE AND ENGINE COOLING": "engine",
    "FUEL/PROPULSION SYSTEM": "engine",
    "FUEL SYSTEM, GASOLINE": "engine",
    "POWER TRAIN": "gearbox",
    "ELECTRICAL SYSTEM": "electrical",
    "SERVICE BRAKES": "brakes",
    "SERVICE BRAKES, HYDRAULIC": "brakes",
    "STEERING": "steering",
    "SUSPENSION": "suspension",
    "WHEELS": "wheels",
    "TIRES": "wheels",
}
SYSTEMS = {
    "Engine": "engine",
    "Fuel": "engine",
    "Air intake": "engine",
    "Exhaust": "engine",
    "Turbo": "engine",
    "Cooling": "engine",
    "Transmission": "gearbox",
    "Electrical": "electrical",
    "Brakes": "brakes",
    "Steering": "steering",
    "Suspension": "suspension",
    "Wheels": "wheels",
}
# Nothing in the graph can explain these, so the right answer is no answer.
OUTSIDE = {
    "AIR BAGS",
    "SEAT BELTS",
    "SEATS",
    "STRUCTURE",
    "EXTERIOR LIGHTING",
    "VISIBILITY",
    "VISIBILITY/WIPER",
    "LATCHES/LOCKS/LINKAGES",
    "FORWARD COLLISION AVOIDANCE",
    "LANE DEPARTURE",
    "BACK OVER PREVENTION",
}


class Complaint(BaseModel):
    id: int
    model: str
    text: str
    area: str | None
    """The system that the owner chose. None if the graph covers no such system."""


class Score(BaseModel):
    complaints: int
    answered: float
    """Share of complaints where the words gave at least one symptom."""
    first: float
    """Of the answered ones: the right system is the first choice."""
    top_two: float
    average: float
    """`first`, as the average over the systems, so that the many engine cases do not decide."""
    quiet_outside: float
    """Share of complaints outside the graph where Ustaad named nothing."""


# --- data --------------------------------------------------------------------


def fetch(cars: list[tuple[str, str]], folder: Path = DATA, url: str = URL) -> None:
    """Keep the answers of the agency on disk. The texts are not part of this repository."""
    folder.mkdir(parents=True, exist_ok=True)
    with httpx.Client(timeout=60) as client:
        for make, model in cars:
            for year in YEARS:
                path = folder / f"{make}_{model}_{year}.json"
                if path.exists():
                    continue
                query = {"make": make, "model": model, "modelYear": year}
                response = client.get(url, params=query)
                if response.status_code == 400:  # the car was not sold in this year
                    path.write_text('{"results": []}')
                    continue
                response.raise_for_status()
                path.write_text(response.text)
                time.sleep(0.2)


def area_of(components: str) -> tuple[bool, str | None]:
    """(usable, area). Complaints about several systems have no single right answer."""
    if components in AREAS:
        return True, AREAS[components]
    parts = {p.strip() for p in components.split(",")}
    if parts <= OUTSIDE:
        return True, None
    return False, None


def clean(text: str) -> str:
    """Take out what a form or an official wrote: it can name the right system."""
    text = re.sub(r"(campaign number:?\s*\S+)\s*\([^)]*\)", r"\1", text, flags=re.IGNORECASE)
    return re.sub(r"\bfailure mileage\b", "distance", text, flags=re.IGNORECASE)


def load(cars: list[tuple[str, str]], folder: Path = DATA) -> list[Complaint]:
    found: dict[int, Complaint] = {}
    for make, model in cars:
        for year in YEARS:
            path = folder / f"{make}_{model}_{year}.json"
            for row in json.loads(path.read_text())["results"] if path.exists() else []:
                usable, area = area_of(row["components"])
                if usable and row["summary"]:
                    found[row["odiNumber"]] = Complaint(
                        id=row["odiNumber"], model=model, text=clean(row["summary"]), area=area
                    )
    return [found[i] for i in sorted(found)]


# --- Ustaad ------------------------------------------------------------------


def rank_areas(engine: Engine, variant_id: str, text: str) -> list[str]:
    """Systems from most to least likely. Empty if the words match no symptom."""
    obs = Observations(
        variant_id=variant_id,
        symptoms=match_symptoms(text, engine.k, variant_id),
        dtcs=find_dtcs(text, engine.k),
    )
    if not obs.symptoms and not obs.dtcs:
        return []
    weight: Counter[str] = Counter()
    for fault_id, p in engine.posterior(obs).items():
        if fault_id != UNKNOWN and (area := SYSTEMS.get(engine.k.faults[fault_id].system)):
            weight[area] += p
    return [area for area, _ in weight.most_common()]


def score(ranked: list[tuple[str | None, list[str]]]) -> Score:
    """`ranked` holds the right area and the areas that were named, for each complaint."""
    inside = [(right, named) for right, named in ranked if right]
    outside = [named for right, named in ranked if not right]
    answered = [(right, named) for right, named in inside if named]
    n = len(answered) or 1
    by_area: dict[str, list[bool]] = defaultdict(list)
    for right, named in answered:
        by_area[right].append(right == named[0])
    return Score(
        complaints=len(ranked),
        answered=len(answered) / (len(inside) or 1),
        first=sum(right == named[0] for right, named in answered) / n,
        top_two=sum(right in named[:2] for right, named in answered) / n,
        average=sum(sum(hits) / len(hits) for hits in by_area.values()) / (len(by_area) or 1),
        quiet_outside=sum(not named for named in outside) / (len(outside) or 1),
    )


def interval(hits: list[bool], rounds: int = 2000, seed: int = 1) -> tuple[float, float]:
    """95% range of a share, by drawing the complaints again and again."""
    rng = random.Random(seed)
    n = len(hits)
    shares = sorted(sum(rng.choices(hits, k=n)) / n for _ in range(rounds))
    return shares[int(0.025 * rounds)], shares[int(0.975 * rounds)]


# --- what to compare with ------------------------------------------------------


def most_common(train: list[Complaint]) -> list[str]:
    return [a for a, _ in Counter(c.area for c in train if c.area).most_common()]


class WordCounter:
    """A plain text classifier (naive Bayes on words) that learns from the TUNE cars."""

    def __init__(self, train: list[Complaint]) -> None:
        self.words: dict[str, Counter[str]] = defaultdict(Counter)
        self.areas: Counter[str] = Counter()
        for c in train:
            if c.area:
                self.areas[c.area] += 1
                self.words[c.area].update(self._split(c.text))
        self.size = len({w for counts in self.words.values() for w in counts})

    @staticmethod
    def _split(text: str) -> set[str]:
        return set(re.findall(r"[a-z]{3,}", text.lower()))

    def rank(self, text: str) -> list[str]:
        found = self._split(text)
        points = {
            area: log(n)
            + sum(
                log((self.words[area][w] + 1) / (self.words[area].total() + self.size))
                for w in found
            )
            for area, n in self.areas.items()
        }
        return sorted(points, key=points.get, reverse=True)


def compare(k: Knowledge, variant_id: str, train: list[Complaint], test: list[Complaint]) -> None:
    engine = Engine(k, Evidence())
    ranked = [(c.area, rank_areas(engine, variant_id, c.text)) for c in test]
    s = score(ranked)
    answered = [(c, named) for c, (_, named) in zip(test, ranked, strict=True) if c.area and named]
    low, high = interval([c.area == named[0] for c, named in answered])
    print(f"{s.complaints} complaints, {sum(c.area is None for c in test)} outside the graph")
    print(f"  Words understood:          {s.answered:.1%}")
    print(f"  Right system first:        {s.first:.1%} (95% range {low:.1%} to {high:.1%})")
    print(f"  Right system in first two: {s.top_two:.1%}")
    print(f"  Average over the systems:  {s.average:.1%}")
    print(f"  Quiet if outside:          {s.quiet_outside:.1%}")
    usual, classifier = most_common(train), WordCounter(train)
    n = len(answered)
    print("  On the same answered complaints:")
    print(f"    Always the usual system: {sum(c.area == usual[0] for c, _ in answered) / n:.1%}")
    trained = score([(c.area, classifier.rank(c.text)) for c, _ in answered])
    print(f"    Trained word classifier: {trained.first:.1%} (average {trained.average:.1%})")
    for area in usual:
        here = [(c.area == named[0]) for c, named in answered if c.area == area]
        total = sum(c.area == area for c in test)
        if here:
            share = sum(here) / len(here)
            print(f"    {area:11} {share:6.1%} right of {len(here)} answered, {total} in all")


if __name__ == "__main__":
    # Nearly all of these cars are automatic.
    variant = sys.argv[1] if len(sys.argv) > 1 else "kiger-10t-cvt"
    fetch(TUNE + TEST)
    tune, test = load(TUNE), load(TEST)
    print("TUNE cars")
    compare(load_seed(), variant, tune, tune)
    print("TEST cars")
    compare(load_seed(), variant, tune, test)
