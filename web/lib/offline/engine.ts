/**
 * The diagnosis engine for phones without a network.
 *
 * A copy of api/ustaad/engine.py and of the word matcher in api/ustaad/language.py.
 * engine.test.ts checks it against answers of the Python version, so change both.
 */

import type {
  AnswerResult,
  Catalog,
  Check,
  Diagnosis,
  Notice,
  Reason,
  Repair,
  Severity,
  Sign,
  Understanding,
} from "@/lib/api";

type Links = Record<string, number>;

export type OfflineFault = {
  id: string;
  name: string;
  system: string;
  component: string;
  applies: string;
  severity: Severity;
  rate: number;
  hv: boolean;
  symptoms: Links;
  dtcs: Links;
  checks: Links;
  repair: {
    minutes: number;
    tools: string[];
    steps: Repair["steps"];
    parts: Repair["parts"];
  };
};

/** Must match FORMAT in api/ustaad/offline.py. */
export const FORMAT = 4;

export type Bundle = {
  format: number;
  made_at?: string;
  catalog?: Catalog;
  lang: string;
  limits: Record<string, number>;
  tags: Record<string, string[]>;
  words: Record<string, { names: string[]; words: string[] }>;
  symptoms: Record<string, string>;
  dtcs: Record<string, string>;
  checks: Record<string, Check & { runs_engine: boolean }>;
  /** Symptom to the check that must say "no" before anybody runs the engine. */
  check_first: Record<string, string>;
  /** By variant: symptoms, codes and checks that alone mean "do not drive". */
  danger: Record<string, string[]>;
  safety: Repair["safety"];
  faults: OfflineFault[];
  notices: (Notice & { variant_id: string })[];
  evidence: {
    variant_fault: Record<string, Links>;
    fault: Links;
    fault_symptom: Record<string, Links>;
    fault_dtc: Record<string, Links>;
  };
};

export type Observations = {
  variant_id: string;
  symptoms: string[];
  dtcs: string[];
  answers: { check_id: string; result: AnswerResult; by_car?: boolean }[];
};

const UNKNOWN = "unknown";
const sum = (values: Iterable<number>) => [...values].reduce((a, b) => a + b, 0);

function normalise(scores: Map<string, number>): Map<string, number> {
  const total = sum(scores.values());
  return new Map([...scores].map(([f, p]) => [f, total > 0 ? p / total : 1 / scores.size]));
}

function entropy(dist: Map<string, number>): number {
  let bits = 0;
  for (const p of dist.values()) if (p > 0) bits -= p * Math.log2(p);
  return bits;
}

const round4 = (n: number) => Math.round(n * 1e4) / 1e4;

export class OfflineEngine {
  private readonly faults = new Map<string, OfflineFault>();

  constructor(private readonly b: Bundle) {
    for (const f of b.faults) this.faults.set(f.id, f);
  }

  faultsFor(variant: string) {
    const tags = this.b.tags[variant] ?? [];
    return this.b.faults.filter((f) => tags.includes(f.applies));
  }

  // --- probabilities ------------------------------------------------------

  private priors(variant: string, faults: OfflineFault[]): Map<string, number> {
    const { PRIOR_STRENGTH, VARIANT_STRENGTH, UNKNOWN_PRIOR } = this.b.limits;
    const seen = this.b.evidence.variant_fault;
    const rates = sum(faults.map((f) => f.rate));
    const jobs = new Map(Object.entries(seen).map(([v, counts]) => [v, sum(Object.values(counts))]));
    const here = seen[variant] ?? {};
    const priors = new Map<string, number>();
    for (const f of faults) {
      const others = [...jobs.keys()].filter(
        (v) => v !== variant && this.b.tags[v]?.includes(f.applies),
      );
      const cases = sum(others.map((v) => seen[v][f.id] ?? 0));
      const similar =
        ((PRIOR_STRENGTH * f.rate) / rates + cases) /
        (PRIOR_STRENGTH + sum(others.map((v) => jobs.get(v)!)));
      priors.set(
        f.id,
        (VARIANT_STRENGTH * similar + (here[f.id] ?? 0)) /
          (VARIANT_STRENGTH + (jobs.get(variant) ?? 0)),
      );
    }
    const total = sum(priors.values());
    return new Map([...priors].map(([f, p]) => [f, ((1 - UNKNOWN_PRIOR) * p) / total]));
  }

  private link(f: OfflineFault, kind: "symptom" | "dtc", key: string): number {
    const { LINK_STRENGTH, SYMPTOM_LEAK, DTC_LEAK } = this.b.limits;
    const e = this.b.evidence;
    const [seed, counts] =
      kind === "symptom"
        ? [f.symptoms[key] ?? SYMPTOM_LEAK, e.fault_symptom]
        : [f.dtcs[key] ?? DTC_LEAK, e.fault_dtc];
    return (
      (LINK_STRENGTH * seed + (counts[f.id]?.[key] ?? 0)) / (LINK_STRENGTH + (e.fault[f.id] ?? 0))
    );
  }

  private pYes(fault: string, check: string, byCar = false): number {
    if (fault === UNKNOWN) return this.b.limits.UNKNOWN_CHECK;
    const { CHECK_LEAK, CAR_CHECK_LEAK } = this.b.limits;
    return this.faults.get(fault)!.checks[check] ?? (byCar ? CAR_CHECK_LEAK : CHECK_LEAK);
  }

  private posterior(o: Observations): Map<string, number> {
    const { UNKNOWN_PRIOR, UNKNOWN_SYMPTOM, UNKNOWN_DTC } = this.b.limits;
    const faults = this.faultsFor(o.variant_id);
    const symptoms = new Set(o.symptoms);
    const dtcs = new Set(o.dtcs);
    const scores = this.priors(o.variant_id, faults);
    for (const f of faults) {
      let p = scores.get(f.id)!;
      for (const s of symptoms) p *= this.link(f, "symptom", s);
      for (const d of dtcs) p *= this.link(f, "dtc", d);
      scores.set(f.id, p);
    }
    scores.set(
      UNKNOWN,
      UNKNOWN_PRIOR * UNKNOWN_SYMPTOM ** symptoms.size * UNKNOWN_DTC ** dtcs.size,
    );
    for (const a of o.answers) {
      if (a.result === "skip") continue;
      for (const [f, score] of scores) {
        const p = this.pYes(f, a.check_id, a.by_car);
        scores.set(f, score * (a.result === "yes" ? p : 1 - p));
      }
    }
    return normalise(scores);
  }

  // --- choosing the next check --------------------------------------------

  private gain(post: Map<string, number>, check: string): number {
    const yes = new Map([...post].map(([f, p]) => [f, p * this.pYes(f, check)]));
    const no = new Map([...post].map(([f, p]) => [f, p * (1 - this.pYes(f, check))]));
    const pYes = sum(yes.values());
    return entropy(post) - (pYes * entropy(normalise(yes)) + (1 - pYes) * entropy(normalise(no)));
  }

  private scoredChecks(post: Map<string, number>, asked: Set<string>): [number, string][] {
    const { SETUP_MINUTES } = this.b.limits;
    const options = new Set<string>();
    for (const f of post.keys()) {
      for (const c of Object.keys(this.faults.get(f)?.checks ?? {})) if (!asked.has(c)) options.add(c);
    }
    return [...options].map((c): [number, string] => [
      this.gain(post, c) / (SETUP_MINUTES + this.b.checks[c].minutes),
      c,
    ]);
  }

  private bestCheck(post: Map<string, number>, asked: Set<string>): string | null {
    const { MIN_GAIN_BITS, SETUP_MINUTES } = this.b.limits;
    const useful = this.scoredChecks(post, asked).filter(
      ([score, c]) => score * (SETUP_MINUTES + this.b.checks[c].minutes) >= MIN_GAIN_BITS,
    );
    return highest(useful);
  }

  /** The check to do now, and the checks that must wait. See _keep_engine_off in engine.py. */
  private keepEngineOff(o: Observations): { now: string | null; waiting: string[] } {
    const usable = new Set(this.faultsFor(o.variant_id).flatMap((f) => Object.keys(f.checks)));
    const results = new Map(o.answers.map((a) => [a.check_id, a.result]));
    const first = o.symptoms
      .map((s) => this.b.check_first[s])
      .filter((c) => c && usable.has(c) && results.get(c) !== "no");
    if (!first.length) return { now: null, waiting: [] };
    return {
      now: first.find((c) => !results.has(c)) ?? null,
      waiting: Object.keys(this.b.checks).filter((c) => this.b.checks[c].runs_engine),
    };
  }

  /** Every check that is left, the most useful per minute first. For practice. */
  rankChecks(o: Observations): { id: string; value: number }[] {
    const { now, waiting } = this.keepEngineOff(o);
    const asked = new Set([...o.answers.map((a) => a.check_id), ...waiting]);
    return this.scoredChecks(this.posterior(o), asked)
      .sort(([p, c], [q, d]) => Number(d === now) - Number(c === now) || q - p || (c < d ? 1 : -1))
      .map(([value, id]) => ({ id, value }));
  }

  private confirmingCheck(fault: string, asked: Set<string>): string | null {
    const options = Object.entries(this.faults.get(fault)!.checks)
      .filter(([c, p]) => p >= this.b.limits.CONFIRMING_CHECK && !asked.has(c))
      .map(([c, p]): [number, string] => [p, c]);
    return highest(options);
  }

  // --- result -------------------------------------------------------------

  private reasons(f: OfflineFault, o: Observations): Reason[] {
    const { CONFIRMING_CHECK, CHECK_LEAK } = this.b.limits;
    return [
      ...[...new Set(o.symptoms)].map(
        (id): Reason => ({
          kind: "symptom",
          id,
          label: this.b.symptoms[id] ?? id,
          supports: id in f.symptoms,
        }),
      ),
      ...[...new Set(o.dtcs)].map(
        (id): Reason => ({ kind: "dtc", id, label: this.b.dtcs[id] ?? id, supports: id in f.dtcs }),
      ),
      ...o.answers
        .filter((a) => a.result !== "skip")
        .map(
          (a): Reason => ({
            kind: "check",
            id: a.check_id,
            label: this.b.checks[a.check_id]?.ask ?? a.check_id,
            supports:
              (a.result === "yes") === (f.checks[a.check_id] ?? CHECK_LEAK) >= CONFIRMING_CHECK,
          }),
        ),
    ];
  }

  private alsoCheck(f: OfflineFault, o: Observations): Sign[] {
    const yes = new Set(o.answers.filter((a) => a.result === "yes").map((a) => a.check_id));
    return this.reasons(f, o)
      .filter((r) => !r.supports && (r.kind !== "check" || yes.has(r.id)))
      .filter((r) => this.b.danger[o.variant_id]?.includes(r.id))
      .map(({ kind, id, label }) => ({ kind, id, label }));
  }

  diagnose(o: Observations): Diagnosis {
    const { CONFIRMING_CHECK, MAX_CHECKS, CONFIDENT, LIKELY } = this.b.limits;
    const measured = o.answers.some((a) => a.result === "yes");
    if (!o.symptoms.length && !o.dtcs.length && !measured) {
      return { status: "need_symptom", candidates: [], unknown_probability: 0, next_check: null, notices: [], also_check: [] };
    }
    const post = this.posterior(o);
    const ranked = [...post]
      .filter(([f]) => f !== UNKNOWN)
      .sort(([f, p], [g, q]) => q - p || (f < g ? -1 : 1));
    const candidates = ranked
      .slice(0, 5)
      .filter(([, p]) => p >= 0.01)
      .map(([id, p]) => {
        const f = this.faults.get(id)!;
        return {
          fault_id: id,
          name: f.name,
          system: f.system,
          component: f.component,
          severity: f.severity,
          hv: f.hv,
          probability: round4(p),
          reasons: this.reasons(f, o),
        };
      });
    const notices = this.b.notices.filter(
      (n) =>
        n.variant_id === o.variant_id &&
        candidates.some(
          (c) => c.fault_id === n.fault_id && c.probability >= this.b.limits.SHOW_NOTICE_FROM,
        ),
    );
    const result = (status: Diagnosis["status"], check: string | null = null): Diagnosis => ({
      status,
      candidates,
      unknown_probability: round4(post.get(UNKNOWN)!),
      next_check: check ? this.b.checks[check] : null,
      notices,
      also_check: status === "diagnosed" ? this.alsoCheck(this.faults.get(ranked[0][0])!, o) : [],
    });

    const asked = new Set(o.answers.map((a) => a.check_id));
    const [top, topP] = ranked[0];
    const topChecks = this.faults.get(top)!.checks;
    const confirmed = o.answers.some(
      (a) => a.result === "yes" && (topChecks[a.check_id] ?? 0) >= CONFIRMING_CHECK,
    );
    const sure = topP >= CONFIDENT;
    if (asked.size >= MAX_CHECKS && !(sure && confirmed)) return result("handover");
    const { now, waiting } = this.keepEngineOff(o);
    if (now) return result("ask", now);
    for (const c of waiting) asked.add(c);
    if (sure) {
      if (confirmed) return result("diagnosed");
      const check = this.confirmingCheck(top, asked);
      if (check) return result("ask", check);
    }
    const check = this.bestCheck(post, asked);
    if (check) return result("ask", check);
    return result(topP >= LIKELY && confirmed ? "diagnosed" : "handover");
  }

  /** High voltage steps never leave the server without the safety answers, so not here. */
  repair(faultId: string): Repair | null {
    const f = this.faults.get(faultId);
    if (!f) return null;
    if (f.hv) {
      const nothing = { minutes: null, tools: [], steps: [], parts: [] };
      return { locked: true, needs_network: true, safety: this.b.safety, ...nothing };
    }
    return { locked: false, safety: [], ...f.repair };
  }

  // --- words --------------------------------------------------------------

  understand(text: string, variant: string): Understanding {
    const clean = clearText(text);
    const known = new Set(this.faultsFor(variant).flatMap((f) => Object.keys(f.symptoms)));
    const symptoms = Object.entries(this.b.words)
      .filter(
        ([id, { names, words }]) =>
          known.has(id) &&
          (names.some((n) => clean.includes(clearText(n))) || words.some((w) => contains(clean, w))),
      )
      .map(([id]) => id);
    const codes = text.toUpperCase().match(/\b[PCBU][0-3][0-9A-F]{3}\b/g) ?? [];
    return {
      symptoms,
      dtcs: [...new Set(codes)].filter((c) => c in this.b.dtcs),
      source: "offline",
    };
  }
}

/** The highest score. On a tie the later id wins, as in Python's max() over pairs. */
function highest(scored: [number, string][]): string | null {
  let best: [number, string] | null = null;
  for (const s of scored) {
    if (!best || s[0] > best[0] || (s[0] === best[0] && s[1] > best[1])) best = s;
  }
  return best && best[1];
}

function clearText(text: string): string {
  return text
    .toLowerCase()
    .normalize("NFKD")
    .replaceAll("\u093c", "")
    .replaceAll("\u0901", "\u0902")
    .replaceAll("’", "'")
    .normalize("NFC")
    .replace(/[\s-]+/g, " ");
}

const NEGATIVE = String.raw`(?:not|no|never|without|none|\w+n't)`;
const FILLER =
  "(?:a|any|the|this|have|has|had|see|seen|get|got|hear|feel|notice|on|of|sign|signs)";
/** Text that ends like this takes back the English words after it: "there is no ...". */
const DENIED = new RegExp(String.raw`(?:^|[^\w'])${NEGATIVE}(?: ${FILLER}){0,4} $`);

/** "a ~ b" allows up to three words between a and b. The rules are those of the API. */
function english(phrase: string): RegExp {
  const space = String.raw`[^\w.!?;]+`;
  const gap = String.raw`\w*${space}(?:(?!${NEGATIVE}\b)[\w']+${space}){0,3}`;
  const parts = phrase.split(" ~ ").map((p) => p.replace(/[.*+?^${}()|[\]\\/]/g, "\\$&"));
  return new RegExp(`\\b${parts.join(gap)}${phrase.length <= 5 ? "\\b" : ""}`, "g");
}

type Prepared = { parts: string[]; pattern: RegExp | null };
const prepared = new Map<string, Prepared>();

function prepare(word: string): Prepared {
  const known = prepared.get(word);
  if (known) return known;
  const phrase = clearText(word);
  const made = /[^\x00-\x7f]/.test(phrase)
    ? {
        parts: [/^[\u0b80-\u0bff]/.test(phrase) ? phrase.replace(/[\u0bbe-\u0bcd]+$/, "") : phrase],
        pattern: null,
      }
    : { parts: phrase.split(" ~ "), pattern: english(phrase) };
  prepared.set(word, made);
  return made;
}

function contains(text: string, word: string): boolean {
  const { parts, pattern } = prepare(word);
  if (!parts.every((p) => text.includes(p))) return false;
  if (!pattern) return true;
  return [...text.matchAll(pattern)].some(
    (m) => !DENIED.test(text.slice(Math.max(0, m.index - 60), m.index)),
  );
}
