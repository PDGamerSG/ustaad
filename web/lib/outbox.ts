import { create } from "zustand";
import { persist } from "zustand/middleware";

import { ApiError, post } from "@/lib/api";

export type QueuedJob = { workshopId: string; body: { id: string } & Record<string, unknown> };

type Outbox = { jobs: QueuedJob[]; sending: boolean };

/** Jobs that were closed without a network. They stay on the phone until they are sent. */
export const useOutbox = create<Outbox>()(
  persist((): Outbox => ({ jobs: [], sending: false }), {
    name: "ustaad-outbox",
    partialize: ({ jobs }) => ({ jobs }),
  }),
);

export function queueJob(job: QueuedJob) {
  useOutbox.setState((s) => ({ jobs: [...s.jobs, job] }));
}

const remove = (id: string) =>
  useOutbox.setState((s) => ({ jobs: s.jobs.filter((j) => j.body.id !== id) }));

/**
 * Sends the jobs of one workshop, oldest first. Each job has its own id, so a job
 * that arrives twice counts once. Stops at the first network problem.
 */
export async function sendQueue(workshopId: string): Promise<{ sent: number; refused: number }> {
  const result = { sent: 0, refused: 0 };
  if (useOutbox.getState().sending) return result;
  useOutbox.setState({ sending: true });
  try {
    for (const job of useOutbox.getState().jobs.filter((j) => j.workshopId === workshopId)) {
      try {
        await post("/cases", job.body);
        result.sent += 1;
      } catch (error) {
        const status = error instanceof ApiError ? error.status : 0;
        // 401: sign in again. 429, 5xx or no answer: try later. The rest can never succeed.
        if (status < 400 || status === 401 || status === 429 || status >= 500) break;
        result.refused += 1;
      }
      remove(job.body.id);
    }
  } finally {
    useOutbox.setState({ sending: false });
  }
  return result;
}
