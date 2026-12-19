import { describe, expect, it } from "vitest";

import { type Bundle, OfflineEngine } from "@/lib/offline/engine";
import fixture from "@/lib/offline/fixture.json";
import { answerOf, choices, faultChoices, judgeChoice, makeCar, ustaadPath } from "@/lib/practice";

const bundle = fixture.bundle as unknown as Bundle;
const engine = new OfflineEngine(bundle);
const variants = Object.keys(bundle.tags);

/** Repeatable random numbers. */
function numbers(seed: number) {
  return () => {
    seed = (seed * 1664525 + 1013904223) % 4294967296;
    return seed / 4294967296;
  };
}

describe("practice", () => {
  it("offers every fault of a car before any comes twice", () => {
    for (const v of variants) {
      const random = numbers(3);
      const done = new Set<string>();
      const total = engine.faultsFor(v).length;
      for (let i = 0; i < total; i++) done.add(makeCar(engine, v, done, random).fault.id);
      expect(done.size).toBe(total);
    }
  });

  it("always offers the best check, and calls it good", () => {
    const random = numbers(5);
    for (let i = 0; i < 200; i++) {
      const car = makeCar(engine, variants[i % variants.length], new Set(), random);
      const options = choices(engine, car.observations, random);
      const { best } = judgeChoice(engine, car.observations, options[0]);
      expect(options).toContain(best);
      expect(new Set(options).size).toBe(options.length);
      expect(judgeChoice(engine, car.observations, best).good).toBe(true);
    }
  });

  it("calls some choices poor, so that the advice means something", () => {
    const random = numbers(7);
    let poor = 0;
    for (let i = 0; i < 200; i++) {
      const car = makeCar(engine, variants[i % variants.length], new Set(), random);
      const [option] = choices(engine, car.observations, random);
      if (!judgeChoice(engine, car.observations, option).good) poor++;
    }
    expect(poor).toBeGreaterThan(60);
    expect(poor).toBeLessThan(180);
  });

  it("can be solved: the best checks lead to the hidden fault", () => {
    const random = numbers(11);
    let solved = 0;
    for (let i = 0; i < 200; i++) {
      const car = makeCar(engine, variants[i % variants.length], new Set(), random);
      const path = ustaadPath(engine, car);
      const answers = path.map((id) => ({ check_id: id, result: answerOf(car.fault, id) }));
      const end = { ...car.observations, answers };
      if (engine.diagnose(end).candidates[0].fault_id === car.fault.id) solved++;
      expect(faultChoices(engine, car, end, random).map((f) => f.id)).toContain(car.fault.id);
      expect(path.length).toBeLessThanOrEqual(8);
    }
    expect(solved / 200).toBeGreaterThan(0.9);
  });
});
