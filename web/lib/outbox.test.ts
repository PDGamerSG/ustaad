import { afterEach, expect, it, vi } from "vitest";

import { queueJob, sendQueue, useOutbox } from "@/lib/outbox";

afterEach(() => {
  vi.unstubAllGlobals();
  useOutbox.setState({ jobs: [], sending: false });
});

const answers = (...statuses: number[]) =>
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => Response.json({}, { status: statuses.shift() ?? 200 })),
  );

function queueTwo() {
  queueJob({ workshopId: "ws", body: { id: "1" } });
  queueJob({ workshopId: "ws", body: { id: "2" } });
}

it("keeps jobs on the phone when the server asks to slow down", async () => {
  answers(200, 429);
  queueTwo();
  expect(await sendQueue("ws")).toEqual({ sent: 1, refused: 0 });
  expect(useOutbox.getState().jobs.map((j) => j.body.id)).toEqual(["2"]);
});

it("drops a job that can never be accepted", async () => {
  answers(422, 200);
  queueTwo();
  expect(await sendQueue("ws")).toEqual({ sent: 1, refused: 1 });
  expect(useOutbox.getState().jobs).toEqual([]);
});
