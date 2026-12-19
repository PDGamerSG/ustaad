const STEPS: [Intl.RelativeTimeFormatUnit, number][] = [
  ["day", 86_400_000],
  ["hour", 3_600_000],
  ["minute", 60_000],
];

/** "2 hours ago" in the chosen language. */
export function ago(iso: string, now: number, lang: string): string {
  const passed = Math.max(0, now - new Date(iso).getTime());
  const format = new Intl.RelativeTimeFormat(`${lang === "od" ? "or" : lang}-IN`, {
    numeric: "auto",
  });
  const [unit, size] = STEPS.find(([, size]) => passed >= size) ?? ["minute", 60_000];
  return format.format(-Math.floor(passed / size), unit);
}
