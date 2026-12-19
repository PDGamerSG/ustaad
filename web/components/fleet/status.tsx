import { CalendarClock, CircleCheck, CircleDashed, OctagonX, WifiOff } from "lucide-react";

import type { FleetStatus } from "@/lib/api";
import type { Key } from "@/lib/i18n";

export const statusText: Record<FleetStatus, Key> = {
  stop: "stop",
  soon: "soon",
  plan: "plan",
  quiet: "fleetQuiet",
  new: "fleetNew",
  ok: "fleetOk",
};

export const statusIcon = {
  stop: OctagonX,
  soon: CalendarClock,
  plan: CalendarClock,
  quiet: WifiOff,
  new: CircleDashed,
  ok: CircleCheck,
} as const;

/** The colour of a parking bay. The icon says the same without colour. */
export const bay: Record<FleetStatus, string> = {
  stop: "bg-destructive text-white",
  soon: "bg-marigold text-foreground",
  plan: "bg-marigold/40 text-foreground",
  quiet: "bg-card text-foreground ring-1 ring-inset ring-foreground/50",
  new: "bg-card text-foreground ring-1 ring-inset ring-border",
  ok: "bg-dado text-white",
};

export const PROBLEMS: FleetStatus[] = ["stop", "soon", "plan"];
