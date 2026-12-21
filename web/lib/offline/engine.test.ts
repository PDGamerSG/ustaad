import { describe, expect, it } from "vitest";

import { type Bundle, FORMAT, type Observations, OfflineEngine } from "./engine";
import fixture from "./fixture.json";

const engine = new OfflineEngine(fixture.bundle as unknown as Bundle);

describe("the engine in the browser gives the answers of the Python engine", () => {
  it.each(fixture.jobs.map((job, i) => [i, job] as const))("job %i", (_, job) => {
    const d = engine.diagnose(job.observations as Observations);
    expect(d.status).toBe(job.status);
    expect(d.next_check?.id ?? null).toBe(job.next_check);
    expect(d.notices.map((n) => n.id)).toEqual(job.notices);
    expect(d.also_check.map((s) => s.id)).toEqual(job.also_check);
    expect(d.candidates.map((c) => c.fault_id)).toEqual(job.candidates.map(([id]) => id));
    d.candidates.forEach((c, i) => {
      expect(c.probability).toBeCloseTo(job.candidates[i][1] as number, 3);
      expect(c.reasons.map((r) => r.supports)).toEqual(job.supports[i]);
    });
    expect(d.unknown_probability).toBeCloseTo(job.unknown, 3);
  });

  it("covers jobs with and without a notice", () => {
    expect(new Set(fixture.jobs.map((j) => j.notices.length))).toEqual(new Set([0, 1]));
  });

  it("covers jobs with a danger that the found fault does not explain", () => {
    expect(fixture.jobs.filter((j) => j.also_check.length > 0).length).toBeGreaterThan(3);
  });

  it("covers every outcome", () => {
    expect(new Set(fixture.jobs.map((j) => j.status))).toEqual(
      new Set(["ask", "diagnosed", "handover", "need_symptom"]),
    );
  });

  it.each(fixture.sayings.map((s) => [s.variant_id, s.text, s] as const))(
    "%s: %s",
    (variant, text, saying) => {
      const heard = engine.understand(text, variant);
      expect([...heard.symptoms].sort()).toEqual([...saying.symptoms].sort());
      expect(heard.dtcs).toEqual(saying.dtcs);
    },
  );
});

it("reads the format that the API writes", () => {
  expect(fixture.bundle.format).toBe(FORMAT);
});

describe("repairs without a network", () => {
  it("keeps high voltage steps locked", () => {
    const locked = engine.repair("ev_interlock_open", [])!;
    expect(locked.locked).toBe(true);
    expect(locked.steps).toEqual([]);
    const ids = locked.safety.map((s) => s.id);
    expect(engine.repair("ev_interlock_open", ids.slice(1))!.locked).toBe(true);
    expect(engine.repair("ev_interlock_open", ids)!.steps.length).toBeGreaterThan(3);
  });

  it("speaks the language of the bundle", () => {
    const repair = engine.repair("boost_hose_leak", [])!;
    expect(repair.steps[0].text).toMatch(/[\u0900-\u097f]/);
    expect(repair.steps[0].text_en).toBe("Let the turbo area cool fully.");
  });
});
