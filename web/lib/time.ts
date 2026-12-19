const STEPS: [Intl.RelativeTimeFormatUnit, number][] = [
  ["day", 86_400_000],
  ["hour", 3_600_000],
  ["minute", 60_000],
];

const locale = (lang: string) => `${lang === "od" ? "or" : lang}-IN`;

/** "March 2026" for 2026-03. */
export const month = (iso: string, lang: string): string =>
  new Date(`${iso}-01T00:00:00`).toLocaleDateString(locale(lang), {
    month: "long",
    year: "numeric",
  });

/** "2 hours ago" in the chosen language. */
export function ago(iso: string, now: number, lang: string): string {
  const passed = Math.max(0, now - new Date(iso).getTime());
  const format = new Intl.RelativeTimeFormat(locale(lang), { numeric: "auto" });
  const [unit, size] = STEPS.find(([, size]) => passed >= size) ?? ["minute", 60_000];
  return format.format(-Math.floor(passed / size), unit);
}
