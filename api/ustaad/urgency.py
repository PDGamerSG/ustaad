"""May this car be driven? Used for owners and for the driver in the car.

The engine looks for one fault. A car can have two, and then the second one makes
the first look less likely. So each sign is judged alone as well as together with
the others, and the most serious result counts. What was learned from closed jobs can
raise the urgency but never lower it, because one wrong job must not make a car unsafe.
"""

from ustaad.engine import STOP_WEIGHT, UNKNOWN, Engine, Observations
from ustaad.models import Fault, Severity

SOON_WEIGHT = 0.4

LIKELY_CAUSE = 0.12
MAX_CAUSES = 4
ORDER: list[Severity] = ["plan", "soon", "stop"]


def _level(engine: Engine, obs: Observations) -> Severity:
    weight = dict.fromkeys(ORDER, 0.0)
    for fault_id, p in engine.posterior(obs).items():
        if fault_id != UNKNOWN:
            weight[engine.k.faults[fault_id].severity] += p
    if weight["stop"] >= STOP_WEIGHT:
        return "stop"
    return "soon" if weight["stop"] + weight["soon"] >= SOON_WEIGHT else "plan"


def _causes(engine: Engine, obs: Observations) -> list[Fault]:
    found = engine.diagnose(obs).candidates
    likely = [c for c in found if c.probability >= LIKELY_CAUSE][:3] or found[:1]
    return [engine.k.faults[c.fault_id] for c in likely]


def _alone(obs: Observations) -> list[Observations]:
    """One observation for each sign."""
    one = [{"symptoms": [s]} for s in obs.symptoms] + [{"dtcs": [d]} for d in obs.dtcs]
    one += [{"answers": [a]} for a in obs.answers if a.result == "yes"]
    return [Observations(variant_id=obs.variant_id, **sign) for sign in one]


def _explains(fault: Fault, sign: Observations) -> bool:
    return (
        any(s in fault.symptoms for s in sign.symptoms)
        or any(d in fault.dtcs for d in sign.dtcs)
        or any(fault.checks.get(a.check_id, 0) >= 0.5 for a in sign.answers)
    )


def judge(engine: Engine, obs: Observations) -> tuple[Severity, list[Fault]]:
    """The urgency, and the faults worth naming. Every sign has a fault that explains it."""
    signs = _alone(obs)
    levels = (
        [_level(e, o) for e in (engine, engine.by_seed) for o in [obs, *signs]]
        if signs
        else ["soon"]
    )
    causes = _causes(engine, obs)
    for sign in signs:
        if not any(_explains(f, sign) for f in causes):
            causes += [f for f in _causes(engine, sign)[:1] if f not in causes]
    return max(levels, key=ORDER.index), causes[:MAX_CAUSES]
