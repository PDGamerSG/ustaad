import { expect, test } from "@playwright/test";

import { button, choose, signIn, watchErrors } from "./helpers";

test("a fleet sees a weak car and sends it to a workshop", async ({ page }) => {
  const errors = watchErrors(page);
  await page.goto("/fleet");
  await page.getByLabel("Name of the fleet").fill("City Cabs");
  await button(page, "Make a board").click();
  await page.waitForURL("**/fleet/*");
  const board = page.url();
  await button(page, "Add a car").click();
  await page.getByLabel("Name or number of the car").fill("Cab 7");
  await choose(page, "Car", /^Kwid 1\.0 petrol$/);
  await page.getByRole("button", { name: "Add", exact: true }).click();
  const link = await page.getByRole("link", { name: "Open the in-car screen" }).getAttribute("href");

  await page.goto(link!);
  await expect(page.getByText("Connect Cab 7 to City Cabs?")).toBeVisible();
  expect(page.url()).not.toContain("fleet=");
  await page.getByRole("button", { name: "Connect", exact: true }).click();
  await choose(page, "Signals from", "battery stops charging");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("The battery is not charging", {
    timeout: 30_000,
  });
  await button(page, "Stop the car").click();
  await expect(page.getByText("It does not get your speed, place or name.")).toBeVisible();

  await page.goto(board);
  await expect(page.getByRole("heading", { name: "Cab 7" })).toBeVisible();
  await expect(page.getByText("Alternator not charging")).toBeVisible();
  await choose(page, "Workshop", "Jaipur");
  await button(page, "Send to this workshop").click();
  await expect(page.getByText("Say this code when you arrive")).toBeVisible();

  await page.goto("/workshop");
  await choose(page, "Workshop", "Jaipur");
  await button(page, "Sign in to see them").click();
  await signIn(page);
  await button(page, "Car is here").click();
  await expect(page.getByText("Checks the car has already done: 1")).toBeVisible();
  expect(errors).toEqual([]);
});

test("the example board shows danger first and can be deleted", async ({ page }) => {
  await page.goto("/fleet");
  await button(page, "Look at an example").click();
  await expect(page.getByText("These cars are made up.")).toBeVisible();
  await expect(page.getByRole("heading", { level: 2 }).first()).toHaveText("Cab 02");
  await button(page, "Delete this board").click();
  await page.getByRole("dialog").getByRole("button", { name: "Delete this board" }).click();
  await expect(page.getByText("This board does not exist")).toBeVisible();
});
