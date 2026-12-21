import { expect, test } from "@playwright/test";

import { button, choose, signIn, watchErrors } from "./helpers";
import { compose } from "./stack";

test("a mechanic finds a fault in Hindi and the owner gets a passport", async ({ page }) => {
  const errors = watchErrors(page);
  await page.goto("/workshop");
  await choose(page, "Language", "हिन्दी");
  await button(page, "पिकअप नहीं है").click();
  await button(page, "जाँच शुरू करें").click();
  await expect(page.getByRole("heading", { level: 1 })).toContainText("इंटरकूलर");
  await button(page, "हाँ").click();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("टर्बो होज़ में लीक");
  await button(page, "मरम्मत के स्टेप दिखाएँ").click();
  await expect(page.getByText("टर्बो के आसपास का हिस्सा पूरा ठंडा होने दीजिए।")).toBeVisible();
  await page.getByLabel(/ओडोमीटर/).fill("51000");
  await button(page, "हाँ, ठीक हो गई").click();
  await signIn(page);
  await page.getByRole("link", { name: /सर्विस पासपोर्ट/ }).click();
  await expect(page.getByRole("heading", { name: "कोई बाकी समस्या नहीं" })).toBeVisible();
  await expect(page.getByText("51,000 km")).toBeVisible();
  expect(errors).toEqual([]);
});

test("high voltage steps stay locked until every point is confirmed", async ({ page }) => {
  await page.goto("/workshop");
  await button(page, "Car does not go to READY").click();
  await button(page, "Start checks").click();
  await button(page, "Yes").click();
  await button(page, "Show repair steps").click();
  const unlock = button(page, "Unlock repair steps");
  const points = page.getByRole("checkbox");
  await expect(points).toHaveCount(5);
  for (let i = 0; i < 5; i++) {
    await expect(unlock).toBeDisabled();
    await points.nth(i).click();
  }
  await unlock.click();
  await expect(page.getByText("Put up the high voltage warning signs")).toBeVisible();
});

test("the car warns the driver and the workshop prepares the part", async ({ page }) => {
  await page.goto("/car");
  await choose(page, "Signals from", "battery stops charging");
  const headline = page.getByRole("heading", { level: 1 });
  await expect(headline).toHaveText("The battery is not charging", { timeout: 30_000 });
  await expect(page.getByText("do not switch off on the way")).toBeVisible();
  await expect(page.getByText("It may be")).toBeHidden(); // no detail while driving
  await button(page, "Stop the car").click();
  await expect(page.getByText("Alternator not charging")).toBeVisible();
  await choose(page, "Workshop", "Pune West");
  await button(page, "Tell them I am coming").click();
  await page.waitForURL("**/booking/*");
  const booking = page.url();

  await page.goto("/workshop");
  await choose(page, "Workshop", "Pune West");
  await button(page, "Sign in to see them").click();
  await signIn(page);
  await expect(page.getByText("Alternator not charging")).toBeVisible();
  await button(page, "Part is ready").click();
  await expect(button(page, "Part is ready")).toHaveAttribute("aria-pressed", "true");

  await page.goto(booking);
  await expect(page.getByText("The part is ready. You can go there now.")).toBeVisible();
  await page.goto("/workshop");
  await button(page, "Car is here").click();
  await expect(page.getByText("Checks the car has already done: 1")).toBeVisible();
});

test("a notice from the manufacturer reaches the mechanic", async ({ page }) => {
  const text = "Check the lower clamp first.";
  await page.goto("/console");
  await button(page, "Write a notice").click();
  await signIn(page);
  await page.getByLabel("English").fill(text);
  await page.getByLabel("Hindi (optional)").fill("पहले नीचे वाला क्लैम्प देखिए।");
  await button(page, "Send notice").click();
  await expect(page.getByText("Since the notice: 0 of 0")).toBeVisible();

  await page.goto("/workshop");
  await button(page, "No pickup, whistling sound").click();
  await button(page, "Start checks").click();
  await expect(page.getByText(text)).toBeVisible();
  await button(page, "Start over").click();
  await button(page, "Engine overheating").click();
  await button(page, "Start checks").click();
  await expect(page.getByText(text)).toBeHidden();

  await page.goto("/console");
  await button(page, "End notice").click();
  await expect(button(page, "Write a notice")).toBeVisible();
});

test("a job without a network arrives later, once", async ({ page }) => {
  await page.goto("/workshop");
  await expect(page.getByText("Ready to work without a network")).toBeVisible();
  compose("stop", "web", "api");
  try {
    await page.goto("/workshop");
    await expect(page.getByText("No network. Ustaad works from this phone.")).toBeVisible();
    await button(page, "No pickup, whistling sound").click();
    await button(page, "Start checks").click();
    await button(page, "Yes").click();
    await button(page, "Show repair steps").click();
    await button(page, "Yes, fixed").click();
    await expect(page.getByRole("heading", { name: "Saved on this phone" })).toBeVisible();
    await page.reload();
    await expect(page.getByText("Jobs waiting to be sent: 1")).toBeVisible();
  } finally {
    compose("up", "--detach", "--wait");
  }
  await button(page, "Sign in to send").click({ timeout: 40_000 });
  await signIn(page);
  await expect(page.getByText("Jobs sent: 1")).toBeVisible();
  await expect(page.getByText("Jobs waiting to be sent")).toBeHidden();
});

test("a skill record belongs to the mechanic and moves to a new workshop", async ({ page }) => {
  await page.goto("/workshop");
  await button(page, "No pickup, whistling sound").click();
  await button(page, "Start checks").click();
  await button(page, "Yes").click();
  await button(page, "Show repair steps").click();
  await button(page, "Add a person").click();
  await signIn(page);
  await page.getByLabel("Name", { exact: true }).fill("Selvi");
  await button(page, "Add").click();
  const record = await page.getByRole("dialog").getByRole("link").getAttribute("href");
  await button(page, "It is scanned").click();
  await expect(page.getByRole("combobox", { name: /Who did the job/ })).toContainText("Selvi");
  await button(page, "Yes, fixed").click();
  await expect(page.getByRole("heading", { name: "Job saved" })).toBeVisible();

  await page.goto(record!);
  await expect(page.getByRole("heading", { name: "Selvi" })).toBeVisible();
  await expect(page.getByText("Confirmed repairs: 1")).toBeVisible();
  await expect(page.getByText("1 of 3 faults")).toBeVisible();

  await page.goto(`/workshop?join=${record!.split("/").pop()}`);
  await choose(page, "Workshop", "Jaipur");
  await button(page, "Yes, add").click();
  await signIn(page);
  await expect(page.getByText("Selvi now works at Jaipur")).toBeVisible();

  await page.goto(record!);
  await button(page, "Delete my record").click();
  await page.getByRole("dialog").getByRole("button", { name: "Delete my record" }).click();
  await expect(page.getByText("Your record is deleted.")).toBeVisible();
  await page.reload();
  await expect(page.getByText("This skill record does not exist.")).toBeVisible();
});

test("a learner solves a virtual car", async ({ page }) => {
  const errors = watchErrors(page);
  await page.goto("/workshop");
  await page.getByRole("link", { name: "Practise on a virtual car" }).click();
  await button(page, "Bring in a car").click();
  const checks = page.locator("main button:has-text(' min')");
  await expect(checks).toHaveCount(4);
  await checks.first().click();
  await expect(page.getByText(/Good choice|This check tells you little/)).toBeVisible();
  await button(page, "I know the fault").click();
  await expect(page.getByRole("heading", { name: "Which fault is it?" })).toBeVisible();
  await page.locator("main button").first().click();
  await expect(page.getByText(/^(Right|Not this time)\. It is:$/)).toBeVisible();
  await expect(page.getByText(/^Checks: 1, \d+ min$|^This check shows it$/).first()).toBeVisible();
  await button(page, "Next car").click();
  await expect(checks).toHaveCount(4);
  expect(errors).toEqual([]);
});

test("a danger that the found fault does not explain becomes the next job", async ({ page }) => {
  await page.goto("/workshop");
  await page.getByRole("textbox").first().fill("no pickup, whistling sound and spongy brake, code P0299");
  await button(page, "Add").click();
  await button(page, "Start checks").click();
  const headline = page.getByRole("heading", { level: 1 });
  for (let i = 0; i < 8 && !(await headline.textContent())?.includes("turbo hose"); i++) {
    const question = await headline.textContent();
    await button(page, question?.includes("turbo to intercooler") ? "Yes" : "No").click();
    await expect(headline).not.toHaveText(question ?? "");
  }
  await expect(headline).toHaveText("Leaking turbo hose");
  await expect(page.getByRole("alert").filter({ hasText: "Brake pedal feels soft" })).toBeVisible();
  await button(page, "Show repair steps").click();
  await button(page, "Yes, fixed").click();
  await signIn(page);
  await button(page, "Check this next").click();
  await expect(headline).toContainText("brake pedal");
});
