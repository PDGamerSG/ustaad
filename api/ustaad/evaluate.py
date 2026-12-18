"""Simulate repairs and measure the engine: python -m ustaad.evaluate

A virtual car gets a hidden fault. It shows symptoms, codes and check answers
at random, with the probabilities in the graph. This shows that the engine asks
useful questions and reaches the right answer. It does NOT show accuracy on real
cars, because the same graph makes the cars and diagnoses them.
"""

import random
import sys
from collections import Counter

from pydantic import BaseModel

from ustaad.engine import CHECK_LEAK, Answer, Engine, Observations
from ustaad.knowledge import load_seed
from ustaad.models import Evidence, Fault, Knowledge

MAX_CHECKS = 12


class Score(BaseModel):
    cars: int
    correct: int
    wrong: int
    handover: int
    average_checks: float


def _draw(rng: random.Random, links: dict[str, float]) -> list[str]:
    return [key for key, p in links.items() if rng.random() < p]


def simulate(rng: random.Random, engine: Engine, variant: str, fault: Fault) -> tuple[str, int]:
    obs = Observations(
        variant_id=variant,
        symptoms=_draw(rng, fault.symptoms) or [max(fault.symptoms, key=fault.symptoms.get)],
        dtcs=_draw(rng, fault.dtcs),
    )
    for _ in range(MAX_CHECKS):
        d = engine.diagnose(obs)
        if d.status != "ask":
            break
        yes = rng.random() < fault.checks.get(d.next_check, CHECK_LEAK)
        obs.answers.append(Answer(check_id=d.next_check, result="yes" if yes else "no"))
    if d.status != "diagnosed":
        return "handover", len(obs.answers)
    right = d.candidates[0].fault_id == fault.id
    return ("correct" if right else "wrong"), len(obs.answers)


def evaluate(k: Knowledge, cars: int, seed: int = 1) -> Score:
    rng = random.Random(seed)
    engine = Engine(k, Evidence())
    outcomes, checks = Counter(), 0
    variants = list(k.variants)
    for _ in range(cars):
        variant = rng.choice(variants)
        faults = k.faults_for(variant)
        fault = rng.choices(faults, [f.rate for f in faults])[0]
        outcome, asked = simulate(rng, engine, variant, fault)
        outcomes[outcome] += 1
        checks += asked
    return Score(
        cars=cars,
        correct=outcomes["correct"],
        wrong=outcomes["wrong"],
        handover=outcomes["handover"],
        average_checks=round(checks / cars, 2),
    )


if __name__ == "__main__":
    score = evaluate(load_seed(), int(sys.argv[1]) if len(sys.argv) > 1 else 3000)
    print(f"Simulated cars:  {score.cars}")
    print(f"Right fault:     {score.correct / score.cars:.1%}")
    print(f"Wrong fault:     {score.wrong / score.cars:.1%}")
    print(f"Sent to hotline: {score.handover / score.cars:.1%}")
    print(f"Checks per car:  {score.average_checks}")
