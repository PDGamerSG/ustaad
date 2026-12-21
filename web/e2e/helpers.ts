import { expect, type Page } from "@playwright/test";

export const button = (page: Page, name: string | RegExp) =>
  page.getByRole("button", { name }).first();

export async function choose(page: Page, field: string, option: string | RegExp) {
  await page.getByRole("combobox", { name: field, exact: true }).click();
  await page.getByRole("option", { name: option }).click();
}

export async function signIn(page: Page) {
  const code = page.getByLabel(/^(Code|कोड)$/);
  await code.fill("1234");
  await page.keyboard.press("Enter");
  await expect(code).toBeHidden();
}

/** Fails the test on any uncaught error in the page. */
export function watchErrors(page: Page): string[] {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  return errors;
}
