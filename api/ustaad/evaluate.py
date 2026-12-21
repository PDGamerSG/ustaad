"""Simulate repairs and measure the engine: python -m ustaad.evaluate

A virtual car gets a hidden fault. It shows symptoms, codes and check answers
at random, with the probabilities in the graph. This shows that the engine asks
useful questions and reaches the right answer. It does NOT show accuracy on real
cars, because the same graph makes the cars and diagnoses them. Each virtual car has
one fault, so this also does not test cars with two.
"""

import random
import sys
from collections import Counter

from pydantic import BaseModel

from ustaad.engine import CAR_CHECK_LEAK, CHECK_LEAK, MAX_CHECKS, Answer, Engine, Observations
from ustaad.knowledge import load_seed
from ustaad.models import Evidence, Fault, Knowledge
from ustaad.signals import load_book


class Score(BaseModel):
    cars: int
    correct: int
    wrong: int
    handover: int
    average_checks: float


def _draw(rng: random.Random, links: dict[str, float]) -> list[str]:
    return [key for key, p in links.items() if rng.random() < p]


def car_answers(rng: random.Random, k: Knowledge, variant: str, fault: Fault) -> list[Answer]:
    """What a connected car measures by itself."""
    tags = k.variants[variant].tags
    results: dict[str, set[str]] = {}
    for r in load_book().rules:
        if r.check and r.applies in tags:
            results.setdefault(r.check, set()).add(r.answer)
    answers = []
    for check, possible in results.items():
        result = "yes" if rng.random() < fault.checks.get(check, CAR_CHECK_LEAK) else "no"
        if result in possible:
            answers.append(Answer(check_id=check, result=result, by_car=True))
    return answers


def simulate(
    rng: random.Random, engine: Engine, variant: str, fault: Fault, connected: bool
) -> tuple[str, int]:
    obs = Observations(
        variant_id=variant,
        symptoms=_draw(rng, fault.symptoms) or [max(fault.symptoms, key=fault.symptoms.get)],
        dtcs=_draw(rng, fault.dtcs),
        answers=car_answers(rng, engine.k, variant, fault) if connected else [],
    )
    given = len(obs.answers)
    for _ in range(MAX_CHECKS + 1):
        d = engine.diagnose(obs)
        if d.status != "ask":
            break
        yes = rng.random() < fault.checks.get(d.next_check, CHECK_LEAK)
        obs.answers.append(Answer(check_id=d.next_check, result="yes" if yes else "no"))
    if d.status != "diagnosed":
        return "handover", len(obs.answers) - given
    right = d.candidates[0].fault_id == fault.id
    return ("correct" if right else "wrong"), len(obs.answers) - given


def evaluate(k: Knowledge, cars: int, seed: int = 1, connected: bool = False) -> Score:
    rng = random.Random(seed)
    engine = Engine(k, Evidence())
    outcomes, checks = Counter(), 0
    variants = list(k.variants)
    for _ in range(cars):
        variant = rng.choice(variants)
        faults = k.faults_for(variant)
        fault = rng.choices(faults, [f.rate for f in faults])[0]
        outcome, asked = simulate(rng, engine, variant, fault, connected)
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
    cars = int(sys.argv[1]) if len(sys.argv) > 1 else 6000
    for connected in (False, True):
        score = evaluate(load_seed(), cars, connected=connected)
        print("Connected car" if connected else "Car without signals")
        print(f"  Simulated cars:  {score.cars}")
        print(f"  Right fault:     {score.correct / score.cars:.1%}")
        print(f"  Wrong fault:     {score.wrong / score.cars:.1%}")
        print(f"  Sent to hotline: {score.handover / score.cars:.1%}")
        print(f"  Checks by hand:  {score.average_checks} per car")
