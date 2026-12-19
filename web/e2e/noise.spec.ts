import { mkdtempSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

import { expect, test } from "@playwright/test";

import { button } from "./helpers";

/** Six seconds of a 2600 Hz whistle over engine rumble, as a WAV file for the fake microphone. */
function whistle(): string {
  const rate = 48_000;
  const samples = rate * 6;
  const wav = Buffer.alloc(44 + samples * 2);
  wav.write("RIFF", 0);
  wav.writeUInt32LE(36 + samples * 2, 4);
  wav.write("WAVEfmt ", 8);
  wav.writeUInt32LE(16, 16);
  wav.writeUInt16LE(1, 20);
  wav.writeUInt16LE(1, 22);
  wav.writeUInt32LE(rate, 24);
  wav.writeUInt32LE(rate * 2, 28);
  wav.writeUInt16LE(2, 32);
  wav.writeUInt16LE(16, 34);
  wav.write("data", 36);
  wav.writeUInt32LE(samples * 2, 40);
  let rumble = 0;
  for (let i = 0; i < samples; i++) {
    rumble = 0.98 * rumble + 0.02 * (Math.random() * 2 - 1);
    const value = 0.15 * Math.sin((2 * Math.PI * 2600 * i) / rate) + 0.5 * rumble;
    wav.writeInt16LE(Math.round(value * 32_000), 44 + i * 2);
  }
  const file = join(mkdtempSync(join(tmpdir(), "ustaad-")), "whistle.wav");
  writeFileSync(file, wav);
  return file;
}

test.use({
  permissions: ["microphone"],
  launchOptions: {
    args: [
      "--use-fake-device-for-media-stream",
      "--use-fake-ui-for-media-stream",
      `--use-file-for-fake-audio-capture=${whistle()}`,
    ],
  },
});

test("the phone hears a whistle and adds the right symptom", async ({ page }) => {
  await page.goto("/workshop");
  await button(page, "Listen to the noise").click();
  await button(page, "Start listening").click();
  await expect(page.getByText("I hear a high, steady tone")).toBeVisible({ timeout: 15_000 });
  await expect(page.getByText(/\((2550|2600|2650) Hz\)/)).toBeVisible();
  await button(page, "When accelerating").click();
  await expect(page.getByRole("button", { name: /Remove: Whistle or hiss/ })).toBeVisible();
});
