import { answerOffline, useNetwork } from "@/lib/offline";

export type Severity = "stop" | "soon" | "plan";
export type AnswerResult = "yes" | "no" | "skip";
export type Outcome = "fixed" | "not_fixed" | "handover";

export type Health = {
  store: string;
  language_models: string[];
  can_translate: boolean;
  can_listen: boolean;
  can_speak: boolean;
  demo_sign_in: boolean;
};

export type Catalog = {
  languages: { id: string; name: string }[];
  variants: { id: string; model: string; name: string; planned: boolean; symptoms: string[] }[];
  symptoms: { id: string; name: string }[];
  checks: { id: string; ask: string; ask_en: string }[];
  dtcs: { code: string; name: string }[];
  workshops: { id: string; name: string; region: string; kind: string }[];
  regions: { id: string; name: string }[];
};

export type Session = { workshop_id: string | null };
export type BrandSession = { brand: boolean };

export type Understanding = { symptoms: string[]; dtcs: string[]; source: string };

export type Reason = {
  kind: "symptom" | "dtc" | "check";
  id: string;
  label: string;
  supports: boolean;
};

export type Candidate = {
  fault_id: string;
  name: string;
  system: string;
  component: string;
  severity: Severity;
  hv: boolean;
  probability: number;
  reasons: Reason[];
};

export type Check = {
  id: string;
  ask: string;
  ask_en: string;
  how: string;
  how_en: string;
  minutes: number;
};

export type Sign = { kind: Reason["kind"]; id: string; label: string };

export type Notice = { id: string; fault_id: string; message: string; created_at: string };

export type Diagnosis = {
  status: "need_symptom" | "ask" | "diagnosed" | "handover";
  candidates: Candidate[];
  unknown_probability: number;
  next_check: Check | null;
  /** From the manufacturer, about a fault that is likely now. */
  notices: Notice[];
  /** Signs of danger that the found fault does not explain. The car may have two faults. */
  also_check: Sign[];
};

export type Repair = {
  locked: boolean;
  /** Set by the phone: only the server can unlock these steps. */
  needs_network?: boolean;
  safety: { id: string; text: string; text_en: string }[];
  minutes: number | null;
  tools: string[];
  steps: { text: string; text_en: string }[];
  parts: { id: string; name: string; price: number; reman_price: number | null }[];
};

export type Triage = {
  understood: boolean;
  symptoms: string[];
  dtcs: string[];
  urgency: Severity | null;
  high_voltage: boolean;
  causes: { fault_id: string; name: string; explanation: string }[];
  cost_low: number | null;
  cost_high: number | null;
};

export type Sample = { t: number; values: Record<string, boolean | number | string> };

export type Assessment = {
  moving: boolean;
  alert: { severity: Severity; title: string; action: string; high_voltage: boolean } | null;
  findings: string[];
  causes: { fault_id: string; name: string; explanation: string }[];
  symptoms: string[];
  dtcs: string[];
  answers: { check_id: string; result: "yes" | "no"; by_car: boolean }[];
  unknown_dtcs: string[];
  trip: string[];
};

export type Recall = {
  id: string;
  fault: string;
  message: string;
  severity: Severity;
  built_from: string | null;
  built_to: string | null;
  high_voltage: boolean;
  parts: string[];
  created_at: string;
};

export type RecallDone = {
  id: string;
  fault: string;
  result: "done" | "not_affected";
  workshop: string;
  date: string;
};

export type Passport = {
  id: string;
  variant_id: string;
  car: string;
  created_at: string;
  status: "empty" | "clear" | "check";
  confirmed_repairs: number;
  open_faults: string[];
  unexplained: number;
  /** Signs of danger that no confirmed repair explains. */
  open_signs: string[];
  odometer_drops: { case_id: string; before_km: number; after_km: number }[];
  jobs: {
    id: string;
    date: string;
    workshop: string;
    region: string;
    outcome: Outcome;
    fault: string | null;
    component: string | null;
    parts: string[];
    odometer_km: number | null;
  }[];
  recalls: Recall[];
  recalls_done: RecallDone[];
};

export type Person = { id: string; name: string };

export type Skills = {
  name: string;
  jobs: number;
  fixed: number;
  high_voltage_fixed: number;
  since: string | null;
  workshops: string[];
  systems: { system: string; fixed: number; done: Person[]; open: Person[] }[];
};

export type BookingStatus = "waiting" | "part_ready" | "part_ordered" | "arrived";

export type Booking = {
  id: string;
  code: string;
  workshop: string;
  car: string;
  status: BookingStatus;
  created_at: string;
};

export type Incoming = Booking & {
  variant_id: string;
  symptoms: string[];
  dtcs: string[];
  answers: { check_id: string; result: "yes" | "no"; by_car: boolean }[];
  passport_id: string | null;
  high_voltage: boolean;
  expected: { name: string; probability: number; parts: string[] }[];
  recall: { fault: string; message: string; parts: string[] } | null;
};

export type FleetStatus = Severity | "quiet" | "new" | "ok";

export type FleetCar = {
  id: string;
  label: string;
  variant_id: string;
  car: string;
  passport_id: string;
  status: FleetStatus;
  since: string | null;
  seen_at: string | null;
  high_voltage: boolean;
  signs: string[];
  causes: { fault_id: string; name: string; explanation: string }[];
  cost_low: number | null;
  cost_high: number | null;
  booking: Booking | null;
  recalls: Recall[];
};

/** What needs a person comes first. */
export type Fleet = { id: string; name: string; example: boolean; cars: FleetCar[] };

export type Insights = {
  generated_at: string;
  jobs: number;
  demo_jobs: number;
  fixed_rate: number;
  came_back: number;
  handover_rate: number;
  average_minutes: number;
  weeks: { start: string; jobs: number; fixed_rate: number | null }[];
  clusters: {
    variant_id: string;
    fault_id: string;
    recent: number;
    expected: number;
    ratio: number;
    p_value: number;
    top_region: string;
    top_region_share: number;
  }[];
  parts: { part_id: string; total: number; by_region: Record<string, number> }[];
  top_faults: { fault_id: string; count: number }[];
  notices: (Notice & {
    variant_id: string;
    ended_at: string | null;
    result: {
      jobs_before: number;
      fixed_before: number;
      jobs_since: number;
      fixed_since: number;
    };
  })[];
  recalls: {
    id: string;
    variant_id: string;
    fault_id: string;
    severity: Severity;
    message: string;
    built_from: string | null;
    built_to: string | null;
    created_at: string;
    ended_at: string | null;
    /** Cars of this model with a service passport. */
    cars: number;
    done: number;
    not_affected: number;
  }[];
  names: Record<"variants" | "faults" | "parts" | "regions", Record<string, string>>;
};

export type NodeKind = "symptom" | "dtc" | "fault" | "check" | "part" | "component";
export type Graph = {
  nodes: { id: string; kind: NodeKind; label: string }[];
  edges: { source: string; target: string; weight: number | null }[];
};

export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
  ) {
    super(message);
  }
}

async function read<T>(response: Response): Promise<T> {
  if (response.ok) return response.json();
  const body = await response.json().catch(() => null);
  const detail = typeof body?.detail === "string" ? body.detail : "The request was refused.";
  throw new ApiError(response.status, detail);
}

/** True if the API did not answer at all, so the request itself may be fine. */
export function isUnreachable(error: unknown): boolean {
  return error instanceof TypeError || (error instanceof ApiError && error.status === 502);
}

async function call<T>(path: string, init?: RequestInit, body?: unknown): Promise<T> {
  try {
    const result = await read<T>(await fetch(`/api${path}`, init));
    if (useNetwork.getState().offline) useNetwork.setState({ offline: false });
    return result;
  } catch (error) {
    if (!isUnreachable(error) || body instanceof FormData) throw error;
    const answer = await answerOffline(path, body);
    if (answer === undefined) throw error;
    useNetwork.setState({ offline: true });
    return answer as T;
  }
}

export const get = <T>(path: string): Promise<T> => call<T>(path);

export function post<T>(path: string, body: unknown): Promise<T> {
  const form = body instanceof FormData;
  return call<T>(
    path,
    {
      method: "POST",
      headers: form ? undefined : { "content-type": "application/json" },
      body: form ? body : JSON.stringify(body),
    },
    body,
  );
}

/** Fetcher for SWR keys of the form [path, body]. */
export function postKey<T>([path, body]: [string, unknown]): Promise<T> {
  return post<T>(path, body);
}

const rupees = new Intl.NumberFormat("en-IN", {
  style: "currency",
  currency: "INR",
  maximumFractionDigits: 0,
});

export const money = (amount: number) => rupees.format(amount);
