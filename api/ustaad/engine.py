"""Diagnosis engine.

Deterministic and stateless: the same evidence always gives the same answer, so
every result can be explained and repeated. No language model is involved.

Method: naive Bayes over the faults that can occur in the variant, plus one
"unknown" fault for problems the graph does not know. The next check is the one
with the highest expected information gain per minute of work.
"""

from functools import cached_property
from math import log2
from typing import Literal

from pydantic import BaseModel, Field

from ustaad.models import Evidence, Fault, Knowledge

UNKNOWN = "unknown"

# How many field cases weigh as much as the seed value.
PRIOR_STRENGTH = 30
VARIANT_STRENGTH = 100
LINK_STRENGTH = 20

# Probability of seeing evidence that the graph does not link to the fault.
SYMPTOM_LEAK = 0.02
DTC_LEAK = 0.01
CHECK_LEAK = 0.08
# A sensor that was read for many seconds is wrong less often than a look or a guess.
CAR_CHECK_LEAK = 0.01

# The unknown fault explains everything a little and nothing well.
UNKNOWN_PRIOR = 0.03
UNKNOWN_SYMPTOM = 0.12
UNKNOWN_DTC = 0.05
UNKNOWN_CHECK = 0.25

CONFIDENT = 0.85
LIKELY = 0.6
CONFIRMING_CHECK = 0.5
MIN_GAIN_BITS = 0.03
SETUP_MINUTES = 10

# After this many checks a person should look at the car with the mechanic.
MAX_CHECKS = 8

# In the seed graph, signs of danger put 37% or more on "stop" faults. Harmless signs
# stay at 17% or less. The limit sits between the two groups.
STOP_WEIGHT = 0.25


class Answer(BaseModel):
    check_id: str
    result: Literal["yes", "no", "skip"]
    by_car: bool = False
    """Measured by the car itself."""


class Observations(BaseModel):
    variant_id: str
    symptoms: list[str] = Field(default_factory=list, max_length=40)
    dtcs: list[str] = Field(default_factory=list, max_length=40)
    answers: list[Answer] = Field(default_factory=list, max_length=60)


class Reason(BaseModel):
    kind: Literal["symptom", "dtc", "check"]
    id: str
    supports: bool


class Candidate(BaseModel):
    fault_id: str
    probability: float
    reasons: list[Reason]


class Sign(BaseModel):
    kind: Literal["symptom", "dtc", "check"]
    id: str


class Diagnosis(BaseModel):
    status: Literal["need_symptom", "ask", "diagnosed", "handover"]
    candidates: list[Candidate]
    unknown_probability: float
    next_check: str | None = None
    also_check: list[Sign] = Field(default_factory=list)
    """Signs of danger that the found fault does not explain. The car may have two faults."""


class Engine:
    def __init__(self, knowledge: Knowledge, evidence: Evidence) -> None:
        self.k = knowledge
        self.e = evidence
        self._prior_of: dict[str, dict[str, float]] = {}

    @cached_property
    def by_seed(self) -> "Engine":
        """The same graph without anything learned from closed jobs."""
        return Engine(self.k, Evidence())

    # --- probabilities ---------------------------------------------------

    def _priors(self, variant_id: str, faults: list[Fault]) -> dict[str, float]:
        """How common each fault is on this car.

        Three levels, each one the starting point of the next: the seed, all other cars
        that can have the fault, then this car. A fault that was seen only once on this car by
        chance keeps the weight that it has on similar cars.
        """
        if variant_id in self._prior_of:
            return dict(self._prior_of[variant_id])
        total_rate = sum(f.rate for f in faults)
        jobs = {v: sum(counts.values()) for v, counts in self.e.variant_fault.items()}
        here = self.e.variant_fault.get(variant_id, {})
        priors = {}
        for f in faults:
            others = [v for v in jobs if v != variant_id and f.applies in self.k.variants[v].tags]
            cases = sum(self.e.variant_fault[v].get(f.id, 0) for v in others)
            similar = (PRIOR_STRENGTH * f.rate / total_rate + cases) / (
                PRIOR_STRENGTH + sum(jobs[v] for v in others)
            )
            priors[f.id] = (VARIANT_STRENGTH * similar + here.get(f.id, 0)) / (
                VARIANT_STRENGTH + jobs.get(variant_id, 0)
            )
        total = sum(priors.values())
        self._prior_of[variant_id] = {f: (1 - UNKNOWN_PRIOR) * p / total for f, p in priors.items()}
        return dict(self._prior_of[variant_id])

    def _link(self, fault: Fault, kind: Literal["symptom", "dtc"], key: str) -> float:
        """Probability of this symptom or code under the fault, seed blended with field data."""
        if kind == "symptom":
            seed = fault.symptoms.get(key, SYMPTOM_LEAK)
            counts = self.e.fault_symptom
        else:
            seed = fault.dtcs.get(key, DTC_LEAK)
            counts = self.e.fault_dtc
        seen = counts.get(fault.id, {}).get(key, 0)
        return (LINK_STRENGTH * seed + seen) / (LINK_STRENGTH + self.e.fault.get(fault.id, 0))

    def _p_yes(self, fault_id: str, check_id: str, by_car: bool = False) -> float:
        if fault_id == UNKNOWN:
            return UNKNOWN_CHECK
        leak = CAR_CHECK_LEAK if by_car else CHECK_LEAK
        return self.k.faults[fault_id].checks.get(check_id, leak)

    def posterior(self, obs: Observations) -> dict[str, float]:
        faults = self.k.faults_for(obs.variant_id)
        scores = self._priors(obs.variant_id, faults)
        scores[UNKNOWN] = UNKNOWN_PRIOR
        symptoms, dtcs = set(obs.symptoms), set(obs.dtcs)
        for f in faults:
            for s in symptoms:
                scores[f.id] *= self._link(f, "symptom", s)
            for d in dtcs:
                scores[f.id] *= self._link(f, "dtc", d)
        scores[UNKNOWN] *= UNKNOWN_SYMPTOM ** len(symptoms) * UNKNOWN_DTC ** len(dtcs)
        for a in obs.answers:
            if a.result == "skip":
                continue
            for fault_id in scores:
                p = self._p_yes(fault_id, a.check_id, a.by_car)
                scores[fault_id] *= p if a.result == "yes" else 1 - p
        return _normalise(scores)

    # --- choosing the next check -----------------------------------------

    def _gain(self, post: dict[str, float], check_id: str) -> float:
        p_yes = sum(p * self._p_yes(f, check_id) for f, p in post.items())
        yes = {f: p * self._p_yes(f, check_id) for f, p in post.items()}
        no = {f: p * (1 - self._p_yes(f, check_id)) for f, p in post.items()}
        after = p_yes * _entropy(_normalise(yes)) + (1 - p_yes) * _entropy(_normalise(no))
        return _entropy(post) - after

    def _best_check(self, post: dict[str, float], asked: set[str]) -> str | None:
        options = {
            c for f in post if f != UNKNOWN for c in self.k.faults[f].checks if c not in asked
        }
        scored = [(self._gain(post, c), c) for c in options]
        scored = [
            (gain / (SETUP_MINUTES + self.k.checks[c].minutes), c)
            for gain, c in scored
            if gain >= MIN_GAIN_BITS
        ]
        return max(scored)[1] if scored else None

    def _confirming_check(self, fault_id: str, asked: set[str]) -> str | None:
        options = [
            (p, c)
            for c, p in self.k.faults[fault_id].checks.items()
            if p >= CONFIRMING_CHECK and c not in asked
        ]
        return max(options)[1] if options else None

    def _keep_engine_off(self, obs: Observations) -> tuple[str | None, set[str]]:
        """(check to do now, checks that must wait).

        After deep water or with an oil warning, one turn of the engine can destroy it. So
        the look at the filter or the dipstick comes first, and only a "no" frees the rest.
        """
        usable = {c for f in self.k.faults_for(obs.variant_id) for c in f.checks}
        results = {a.check_id: a.result for a in obs.answers}
        first = [self.k.symptoms[s].check_first for s in obs.symptoms]
        first = [c for c in first if c in usable and results.get(c) != "no"]
        if not first:
            return None, set()
        waiting = {c.id for c in self.k.checks.values() if c.runs_engine}
        return next((c for c in first if c not in results), None), waiting

    # --- result ----------------------------------------------------------

    def _also_check(self, fault: Fault, obs: Observations) -> list[Sign]:
        said_yes = {a.check_id for a in obs.answers if a.result == "yes"}
        left = [
            Sign(kind=r.kind, id=r.id)
            for r in self._reasons(fault, obs)
            if not r.supports and (r.kind != "check" or r.id in said_yes)
        ]
        return [s for s in left if self.is_danger(obs.variant_id, s)]

    def is_danger(self, variant_id: str, sign: Sign) -> bool:
        """True if this sign alone means that the car must stop.

        Judged by the seed only: closed jobs may teach what is common, never what is safe.
        """
        links = {"symptom": "symptoms", "dtc": "dtcs", "check": "checks"}[sign.kind]
        if not any(sign.id in getattr(f, links) for f in self.k.faults_for(variant_id)):
            return False
        alone = Observations(variant_id=variant_id)
        if sign.kind == "check":
            alone.answers = [Answer(check_id=sign.id, result="yes")]
        else:
            setattr(alone, links, [sign.id])
        return self.by_seed.stop_weight(alone) >= STOP_WEIGHT

    def stop_weight(self, obs: Observations) -> float:
        post = self.posterior(obs)
        return sum(
            p for f, p in post.items() if f != UNKNOWN and self.k.faults[f].severity == "stop"
        )

    def _reasons(self, fault: Fault, obs: Observations) -> list[Reason]:
        reasons = [
            Reason(kind="symptom", id=s, supports=s in fault.symptoms)
            for s in dict.fromkeys(obs.symptoms)
        ]
        reasons += [
            Reason(kind="dtc", id=d, supports=d in fault.dtcs) for d in dict.fromkeys(obs.dtcs)
        ]
        reasons += [
            Reason(
                kind="check",
                id=a.check_id,
                supports=(a.result == "yes")
                == (fault.checks.get(a.check_id, CHECK_LEAK) >= CONFIRMING_CHECK),
            )
            for a in obs.answers
            if a.result != "skip"
        ]
        return reasons

    def _confirmed(self, fault_id: str, obs: Observations) -> bool:
        checks = self.k.faults[fault_id].checks
        return any(
            a.result == "yes" and checks.get(a.check_id, 0) >= CONFIRMING_CHECK for a in obs.answers
        )

    def diagnose(self, obs: Observations) -> Diagnosis:
        measured = any(a.result == "yes" for a in obs.answers)
        if not obs.symptoms and not obs.dtcs and not measured:
            return Diagnosis(status="need_symptom", candidates=[], unknown_probability=0)

        post = self.posterior(obs)
        ranked = sorted(
            ((p, f) for f, p in post.items() if f != UNKNOWN), key=lambda r: (-r[0], r[1])
        )
        candidates = [
            Candidate(
                fault_id=f,
                probability=round(p, 4),
                reasons=self._reasons(self.k.faults[f], obs),
            )
            for p, f in ranked[:5]
            if p >= 0.01
        ]

        def result(status: str, check: str | None = None) -> Diagnosis:
            found = status == "diagnosed"
            return Diagnosis(
                status=status,
                candidates=candidates,
                unknown_probability=round(post[UNKNOWN], 4),
                next_check=check,
                also_check=self._also_check(self.k.faults[top], obs) if found else [],
            )

        asked = {a.check_id for a in obs.answers}
        top_p, top = ranked[0]
        confirmed = self._confirmed(top, obs)

        if len(asked) >= MAX_CHECKS and not (top_p >= CONFIDENT and confirmed):
            return result("handover")

        check_now, waiting = self._keep_engine_off(obs)
        if check_now:
            return result("ask", check_now)
        asked |= waiting

        # Words and codes alone never close a diagnosis. One physical check must agree.
        if top_p >= CONFIDENT:
            if confirmed:
                return result("diagnosed")
            if check := self._confirming_check(top, asked):
                return result("ask", check)
        if check := self._best_check(post, asked):
            return result("ask", check)
        if top_p >= LIKELY and confirmed:
            return result("diagnosed")
        return result("handover")


def _normalise(scores: dict[str, float]) -> dict[str, float]:
    total = sum(scores.values())
    if total <= 0:
        return {k: 1 / len(scores) for k in scores}
    return {k: v / total for k, v in scores.items()}


def _entropy(dist: dict[str, float]) -> float:
    return -sum(p * log2(p) for p in dist.values() if p > 0)
