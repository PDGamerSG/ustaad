import type { Catalog } from "@/lib/api";
import type { JobAnswer } from "@/lib/store";

type Measured = { check_id: string; result: string };

/** A link that opens a job in the workshop with everything known so far. It names no person. */
export function jobLink(car: string, symptoms: string[], dtcs: string[], measured: Measured[] = []) {
  const query = new URLSearchParams({ car, s: symptoms.join(","), d: dtcs.join(",") });
  if (measured.length) query.set("a", measured.map((m) => `${m.check_id}.${m.result}`).join(","));
  return `${location.origin}/workshop?${query}`;
}

/** Reads such a link. Anything the catalogue does not know is dropped. */
export function readJobLink(params: URLSearchParams, catalog: Catalog) {
  const car = catalog.variants.find((v) => v.id === params.get("car"));
  if (!car) return null;
  const list = (key: string) => params.get(key)?.split(",").filter(Boolean) ?? [];
  const answers = list("a").flatMap((item): JobAnswer[] => {
    const [id, result] = item.split(".");
    const check = catalog.checks.find((c) => c.id === id);
    if (!check || (result !== "yes" && result !== "no")) return [];
    return [{ check_id: id, result, ask: check.ask, ask_en: check.ask_en, byCar: true }];
  });
  return {
    passportId: params.get("p"),
    variantId: car.id,
    symptoms: list("s").filter((s) => car.symptoms.includes(s)),
    dtcs: list("d").filter((d) => catalog.dtcs.some((x) => x.code === d)),
    answers: answers.filter((a, i) => answers.findIndex((b) => b.check_id === a.check_id) === i),
  };
}

/** A link that opens the workshop for a car that already has a service passport. */
export function nextJobLink(car: string, passportId: string) {
  return `/workshop?${new URLSearchParams({ car, p: passportId })}`;
}
