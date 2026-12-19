"""Synthetic repair history.

Renault repair records are not public, so the demo generates its own. Jobs are
sampled from the seed graph. One cluster is planted on purpose, so that the
emerging-fault radar has something real to find: leaking turbo hoses on the
Kiger turbo in Rajasthan during the last four weeks.
"""

import random
from datetime import datetime, timedelta

from ustaad.models import Case, Fault, Knowledge

DAYS = 120
JOBS = 1400
CLUSTER = ("kiger-10t", "boost_hose_leak", ("ws-rj-1", "ws-rj-2"), 24)

VARIANT_MIX = {"kwid-10": 24, "triber-10": 30, "kiger-10": 22, "kiger-10t": 14, "duster-13t": 10}


def _draw(rng: random.Random, links: dict[str, float]) -> list[str]:
    return [key for key, p in links.items() if rng.random() < p]


def _job(
    rng: random.Random, number: int, variant: str, fault: Fault, workshop: str, closed_at: datetime
) -> Case:
    symptoms = _draw(rng, fault.symptoms) or [max(fault.symptoms, key=fault.symptoms.get)]
    outcome = rng.choices(["fixed", "not_fixed", "handover"], [79, 14, 7])[0]
    return Case(
        id=f"demo-{number:05d}",
        variant_id=variant,
        workshop_id=workshop,
        symptoms=symptoms,
        dtcs=_draw(rng, fault.dtcs),
        fault_id=None if outcome == "handover" else fault.id,
        outcome=outcome,
        minutes=max(8, round(rng.gauss(34, 12))),
        closed_at=closed_at,
        source="demo",
    )


def generate(k: Knowledge, now: datetime, seed: int = 7) -> list[Case]:
    rng = random.Random(seed)
    workshops = sorted(k.workshops)
    cases = []
    for number in range(JOBS):
        variant = rng.choices(list(VARIANT_MIX), list(VARIANT_MIX.values()))[0]
        faults = sorted(k.faults_for(variant), key=lambda f: f.id)
        fault = rng.choices(faults, [f.rate for f in faults])[0]
        closed_at = now - timedelta(minutes=rng.uniform(0, DAYS * 24 * 60))
        cases.append(_job(rng, number, variant, fault, rng.choice(workshops), closed_at))

    variant, fault_id, cluster_workshops, size = CLUSTER
    for number in range(JOBS, JOBS + size):
        closed_at = now - timedelta(minutes=rng.uniform(0, 26 * 24 * 60))
        workshop = rng.choice(cluster_workshops)
        cases.append(_job(rng, number, variant, k.faults[fault_id], workshop, closed_at))
    return cases
