"use client";

import { useText } from "@/hooks/use-text";
import type { Key } from "@/lib/i18n";
import { cn } from "@/lib/utils";

/**
 * Dashboard symbols, drawn after the shapes used in all cars. Tapping a picture needs
 * no reading, no microphone and no network.
 */
const LIGHTS: { symptom: string; label: Key; red?: boolean; art: React.ReactNode }[] = [
  {
    symptom: "check_engine_light",
    label: "lightEngine",
    art: (
      <>
        <path d="M12 18h6v-5h14v5h5l5 5v5h3v-5h4v17h-4v-5h-3v6H23l-5-5h-6z" />
        <path d="M8 19v15M20 8h12M26 8v5" />
      </>
    ),
  },
  {
    symptom: "oil_light",
    label: "lightOil",
    red: true,
    art: (
      <>
        <path d="M6 20l6-3 5 5h8l4-3h4v4l13-5-12 17H15v-9l-7-2z" />
        <path d="M21 16h8M25 16v6" />
        <path d="M46 26c2 3 2 5 0 5s-2-2 0-5z" fill="currentColor" />
      </>
    ),
  },
  {
    symptom: "overheating",
    label: "lightHeat",
    red: true,
    art: (
      <>
        <path d="M26 6v19a5 5 0 1 0 4 0V6zM30 11h6M30 17h6" />
        <path d="M6 33c4-3 6 3 10 0M40 33c4-3 6 3 10 0M6 41c5-3 8 3 13 0s8 3 13 0 8 3 13 0" />
      </>
    ),
  },
  {
    symptom: "battery_light",
    label: "lightBattery",
    red: true,
    art: <path d="M7 16h42v24H7zM13 16v-5h8v5M35 16v-5h8v5M14 27h9M33 27h10M38 22v10" />,
  },
  {
    symptom: "tyre_warning",
    label: "lightTyre",
    art: (
      <>
        <path d="M17 9c-12 12-11 23-4 31h30c7-8 8-19-4-31M13 40v4M20 40v4M28 40v4M36 40v4M43 40v4" />
        <path d="M28 15v14M28 34v1" strokeWidth="4" />
      </>
    ),
  },
  {
    symptom: "ev_limited_power",
    label: "lightTurtle",
    art: (
      <>
        <path d="M10 33c1-12 8-17 16-17s15 5 16 17zM42 28c4-5 9-3 9 1 0 3-3 4-9 4M10 33H5" />
        <path d="M15 33v6h6v-6M32 33v6h6v-6M26 16v17M17 25h18" />
      </>
    ),
  },
];

type Props = {
  /** Symptoms that can occur in the chosen car. */
  known: string[];
  chosen: string[];
  onToggle: (symptom: string) => void;
  className?: string;
};

export function WarningLights({ known, chosen, onToggle, className }: Props) {
  const t = useText();
  const lights = LIGHTS.filter((l) => known.includes(l.symptom));
  return (
    <fieldset className={className}>
      <legend className="text-sm text-muted-foreground">{t("lightsTitle")}</legend>
      <ul className="mt-2 grid grid-cols-3 gap-2 sm:grid-cols-5">
        {lights.map((l) => {
          const on = chosen.includes(l.symptom);
          return (
            <li key={l.symptom}>
              <button
                type="button"
                aria-pressed={on}
                onClick={() => onToggle(l.symptom)}
                className={cn(
                  "flex h-full min-h-24 w-full flex-col items-center gap-1 rounded-lg bg-[#151b19] px-1 pt-3 pb-2 text-sm leading-tight text-white outline-none focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-ring",
                  on && "ring-3 ring-dado ring-offset-2 ring-offset-background",
                )}
              >
                <svg
                  viewBox="0 0 56 50"
                  className={cn("h-10 w-12", l.red ? "text-[#ff6a55]" : "text-marigold")}
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="3"
                  strokeLinejoin="round"
                  strokeLinecap="round"
                  aria-hidden
                >
                  {l.art}
                </svg>
                {t(l.label)}
              </button>
            </li>
          );
        })}
      </ul>
    </fieldset>
  );
}
