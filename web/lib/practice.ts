/** Training on virtual cars. The hidden fault answers the checks, the engine judges the choices. */

import type { Observations, OfflineEngine, OfflineFault } from "@/lib/offline/engine";

export type VirtualCar = { fault: OfflineFault; observations: Observations };
type Random = () => number;

const OPTIONS = 4;
/** A check this close to the best one is a good choice too. */
const GOOD_ENOUGH = 0.6;

function shuffle<T>(items: T[], random: Random): T[] {
  const out = [...items];
  for (let i = out.length - 1; i > 0; i--) {
    const j = Math.floor(random() * (i + 1));
    [out[i], out[j]] = [out[j], out[i]];
  }
  return out;
}

/** A car with one hidden fault. Faults that were not practised yet come first. */
export function makeCar(
  engine: OfflineEngine,
  variant: string,
  practised: Set<string>,
  random: Random,
): VirtualCar {
  const all = engine.faultsFor(variant);
  const fresh = all.filter((f) => !practised.has(f.id));
  const [fault] = shuffle(fresh.length ? fresh : all, random);
  const draw = (links: Record<string, number>) =>
    Object.keys(links).filter((key) => random() < links[key]);
  const strongest = Object.keys(fault.symptoms).sort(
    (a, b) => fault.symptoms[b] - fault.symptoms[a],
  )[0];
  return {
    fault,
    observations: {
      variant_id: variant,
      symptoms: [...new Set([strongest, ...draw(fault.symptoms)])],
      dtcs: draw(fault.dtcs),
      answers: [],
    },
  };
}

/** What the virtual car shows when a check is done. */
export function answerOf(fault: OfflineFault, check: string): "yes" | "no" {
  return (fault.checks[check] ?? 0) >= 0.5 ? "yes" : "no";
}

/** Four checks to choose from. The best one is always among them. */
export function choices(engine: OfflineEngine, o: Observations, random: Random): string[] {
  const ranked = engine.rankChecks(o).map((c) => c.id);
  const others = shuffle(ranked.slice(1), random).slice(0, OPTIONS - 1);
  return shuffle([...ranked.slice(0, 1), ...others], random);
}

export type Verdict = { good: boolean; best: string };

export function judgeChoice(engine: OfflineEngine, o: Observations, chosen: string): Verdict {
  const ranked = engine.rankChecks(o);
  const value = ranked.find((c) => c.id === chosen)?.value ?? 0;
  return { good: value >= GOOD_ENOUGH * ranked[0].value, best: ranked[0].id };
}

/** Names to choose from at the end: the likely faults, and always the real one. */
export function faultChoices(
  engine: OfflineEngine,
  car: VirtualCar,
  o: Observations,
  random: Random,
): { id: string; name: string }[] {
  const likely = engine
    .diagnose(o)
    .candidates.filter((c) => c.fault_id !== car.fault.id)
    .slice(0, OPTIONS - 1)
    .map((c) => ({ id: c.fault_id, name: c.name }));
  return shuffle([{ id: car.fault.id, name: car.fault.name }, ...likely], random);
}

/** How Ustaad would have solved the same car, to compare with at the end. */
export function ustaadPath(engine: OfflineEngine, car: VirtualCar): string[] {
  const o: Observations = { ...car.observations, answers: [] };
  for (;;) {
    const check = engine.diagnose(o).next_check;
    if (!check) return o.answers.map((a) => a.check_id);
    o.answers = [...o.answers, { check_id: check.id, result: answerOf(car.fault, check.id) }];
  }
}
