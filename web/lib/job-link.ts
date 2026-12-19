import type { Catalog } from "@/lib/api";
import type { JobAnswer } from "@/lib/store";

type Measured = { check_id: string; result: string };

/** A link that opens a job in the workshop with everything known so far. It names no person. */
export function jobLink(car: string, symptoms: string[], dtcs: string[], measured: Measured[] = []) {
  const query = new URLSearchParams({ car, s: symptoms.join(","), d: dtcs.join(",") });
  if (measured.length) query.set("a", measured.map((m) => `${m.check_id}.${m.result}`).join(","));
  return `${location.origin}/workshop?${query}`;
}

/** A link that opens the workshop for a car that already has a service passport. */
export function nextJobLink(car: string, passportId: string) {
  return `/workshop?${new URLSearchParams({ car, p: passportId })}`;
}

/** Connects a car to a fleet. The key is behind the #, so it does not reach any server log. */
export const fleetCarLink = (key: string) => `${location.origin}/car#fleet=${key}`;

export const fleetKeyFrom = (hash: string) => new URLSearchParams(hash.slice(1)).get("fleet");

type Incoming = {
  car: string | null;
  symptoms: string[];
  dtcs: string[];
  measured: Measured[];
  passportId: string | null;
};

/** The start of a job from outside. Anything the catalogue does not know is dropped. */
export function jobFrom(catalog: Catalog, incoming: Incoming) {
  const car = catalog.variants.find((v) => v.id === incoming.car);
  if (!car) return null;
  const answers = new Map<string, JobAnswer>();
  for (const { check_id, result } of incoming.measured) {
    const check = catalog.checks.find((c) => c.id === check_id);
    if (check && (result === "yes" || result === "no")) {
      answers.set(check_id, { check_id, result, ask: check.ask, ask_en: check.ask_en, byCar: true });
    }
  }
  const symptoms = incoming.symptoms.filter((s) => car.symptoms.includes(s));
  const dtcs = incoming.dtcs.filter((d) => catalog.dtcs.some((x) => x.code === d));
  const known = symptoms.length + dtcs.length + answers.size > 0;
  return {
    variantId: car.id,
    passportId: incoming.passportId,
    symptoms,
    dtcs,
    answers: [...answers.values()],
    startedAt: known ? Date.now() : null,
  };
}

export function readJobLink(params: URLSearchParams, catalog: Catalog) {
  const list = (key: string) => params.get(key)?.split(",").filter(Boolean) ?? [];
  return jobFrom(catalog, {
    car: params.get("car"),
    symptoms: list("s"),
    dtcs: list("d"),
    measured: list("a").map((item) => {
      const [check_id, result = ""] = item.split(".");
      return { check_id, result };
    }),
    passportId: params.get("p"),
  });
}
