import { expect, it } from "vitest";

import { ago, month } from "@/lib/time";

const now = Date.parse("2026-12-19T12:00:00Z");

it.each([
  ["2026-12-19T11:59:40Z", "this minute"],
  ["2026-12-19T11:35:00Z", "25 minutes ago"],
  ["2026-12-19T09:10:00Z", "2 hours ago"],
  ["2026-12-14T11:00:00Z", "5 days ago"],
  ["2026-12-19T12:00:30Z", "this minute"], // the clock of the server may be ahead
])("says how long ago %s was", (iso, text) => {
  expect(ago(iso, now, "en")).toBe(text);
});

it("speaks the chosen language", () => {
  expect(ago("2026-12-14T11:00:00Z", now, "hi")).toContain("दिन");
  expect(ago("2026-12-14T11:00:00Z", now, "ta")).toContain("நாட்");
});

it("names a month", () => {
  expect(month("2026-03", "en")).toBe("March 2026");
  expect(month("2026-12", "hi")).toContain("दिसंबर");
});
