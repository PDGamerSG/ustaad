import { create } from "zustand";
import { persist } from "zustand/middleware";

import type { AnswerResult, Person, Sign } from "@/lib/api";

export type JobAnswer = {
  check_id: string;
  result: AnswerResult;
  ask: string;
  ask_en: string;
  /** Measured by the car, not by the mechanic. */
  byCar?: boolean;
};
export type Stage = "complaint" | "checks" | "repair" | "closed";

type Job = {
  stage: Stage;
  symptoms: string[];
  dtcs: string[];
  answers: JobAnswer[];
  safety: string[];
  startedAt: number | null;
  fixedBefore: number | null;
  passportId: string | null;
  odometer: string;
  /** Signs of danger that the repaired fault does not explain. They are the next job. */
  also: Sign[];
  /** Closed without a network. The job waits in the outbox. */
  queued: boolean;
};

type State = Job & {
  lang: string;
  readAloud: boolean;
  variantId: string;
  workshopId: string;
  /** The people of each workshop, kept so that jobs without a network also get a name. */
  crew: Record<string, Person[]>;
  mechanicId: string | null;
  /** The board this person looks after. */
  fleetId: string | null;
  /** Set on the screen in a car that reports to a fleet. */
  fleetCar: { key: string; fleet: string; label: string; variantId: string } | null;
  set: (values: Partial<Omit<State, "set">>) => void;
  addEvidence: (symptoms: string[], dtcs: string[]) => void;
  newJob: () => void;
  /** Starts a second job on the same car, for the signs in `also`. */
  checkAlso: () => void;
};

const emptyJob: Job = {
  stage: "complaint",
  symptoms: [],
  dtcs: [],
  answers: [],
  safety: [],
  startedAt: null,
  fixedBefore: null,
  passportId: null,
  odometer: "",
  also: [],
  queued: false,
};

const merge = (a: string[], b: string[]) => [...new Set([...a, ...b])];

/** Saved on the phone, so a closed tab does not lose the job. */
export const useApp = create<State>()(
  persist(
    (set) => ({
      ...emptyJob,
      lang: "en",
      readAloud: false,
      variantId: "kiger-10t",
      workshopId: "ws-tn-2",
      crew: {},
      mechanicId: null,
      fleetId: null,
      fleetCar: null,
      set: (values) => set(values),
      addEvidence: (symptoms, dtcs) =>
        set((s) => ({
          symptoms: merge(s.symptoms, symptoms),
          dtcs: merge(s.dtcs, dtcs),
          startedAt: s.startedAt ?? Date.now(),
        })),
      newJob: () => set(emptyJob),
      checkAlso: () =>
        set((s) => {
          const ids = (kind: Sign["kind"]) => s.also.filter((a) => a.kind === kind).map((a) => a.id);
          const measured = ids("check");
          return {
            ...emptyJob,
            stage: "checks",
            startedAt: Date.now(),
            passportId: s.passportId,
            odometer: s.odometer,
            symptoms: ids("symptom"),
            dtcs: ids("dtc"),
            answers: s.answers.filter((a) => measured.includes(a.check_id)),
          };
        }),
    }),
    {
      name: "ustaad",
      version: 4,
      migrate: (old) => ({ ...(old as State), ...emptyJob }),
    },
  ),
);
