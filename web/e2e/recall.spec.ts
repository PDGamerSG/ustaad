import { expect, test } from "@playwright/test";

import { button, choose, signIn, watchErrors } from "./helpers";

test("a recall reaches the owner, the workshop and the service passport", async ({ page }) => {
  const errors = watchErrors(page);
  const text = "Fit the stronger hose clamp.";
  await page.goto("/console");
  await button(page, "Start a recall").click();
  await signIn(page);
  await choose(page, "How soon", "Repair within days");
  await page.getByLabel("Built from (optional)").fill("2026-03");
  await page.getByLabel("Built until (optional)").fill("2026-06");
  await page.getByRole("textbox", { name: "English" }).fill(text);
  await page.getByRole("dialog").getByRole("button", { name: "Start recall" }).click();
  await expect(page.getByText("Recall is open")).toBeVisible();
  await expect(page.getByText(/Built March 2026 to June 2026/)).toBeVisible();

  await page.goto("/owner");
  await expect(page.getByRole("heading", { name: text })).toBeVisible();
  await expect(page.getByText("Only for cars built from March 2026 to June 2026.")).toBeVisible();
  await choose(page, "Workshop", "Nashik");
  await button(page, "Tell them I am coming").click();
  await page.waitForURL("**/booking/*");

  await page.goto("/workshop");
  await choose(page, "Workshop", "Nashik");
  await button(page, "Sign in to see them").click();
  await signIn(page);
  await button(page, "Car is here").click();
  await button(page, "Recall work is done").click();
  await expect(button(page, "Recall work is done")).toBeHidden();
  const passport = await page
    .getByRole("link", { name: /service passport/i })
    .first()
    .getAttribute("href");

  await page.goto(passport!);
  await expect(page.getByRole("heading", { name: "Recalls" })).toBeVisible();
  await expect(page.getByText("Nashik Mobile 1")).toBeVisible();
  await expect(page.getByText("No repairs recorded yet")).toBeVisible();

  await page.goto("/console");
  await expect(page.getByText("Done: 1. Not affected: 0.")).toBeVisible();
  await button(page, "End recall").click();
  await expect(button(page, "Start a recall")).toBeVisible();
  await page.goto("/owner");
  await expect(page.getByRole("heading", { name: "Is my car safe to drive?" })).toBeVisible();
  await expect(page.getByRole("heading", { name: text })).toBeHidden();
  expect(errors).toEqual([]);
});

test("a car that must stop says so while it is driven", async ({ page, request }) => {
  const sent = await page.request.post("/api/session?who=brand", { data: { code: "1234" } });
  expect(sent.ok()).toBe(true);
  const recall = await page.request.post("/api/brand/recalls", {
    data: {
      variant_id: "duster-13t",
      fault_id: "boost_hose_leak",
      severity: "stop",
      message: { en: "The hose can touch a hot part." },
    },
  });
  const { id } = await recall.json();
  await page.goto("/car");
  const headline = page.getByRole("heading", { level: 1 });
  await expect(headline).toHaveText("Recall: do not drive this car");
  await expect(page.getByText("The hose can touch a hot part.")).toBeHidden(); // no detail while driving
  await button(page, "Stop the car").click();
  await expect(page.getByText("The hose can touch a hot part.")).toBeVisible();
  await page.request.post(`/api/brand/recalls/${id}/end`, { data: {} });
  const left = await request.post("/api/recalls/open", { data: { variant_id: "duster-13t" } });
  expect(await left.json()).toEqual([]);
});
