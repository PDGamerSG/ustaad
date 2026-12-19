import { CalendarClock, CircleCheck, OctagonX } from "lucide-react";

import type { Severity } from "@/lib/api";
import { cn } from "@/lib/utils";

export const severityIcon = { stop: OctagonX, soon: CalendarClock, plan: CircleCheck } as const;

const look: Record<Severity, string> = {
  stop: "text-destructive",
  soon: "text-[#7a4b00]",
  plan: "text-dado",
};

export function SeverityLabel({
  severity,
  children,
  className,
}: {
  severity: Severity;
  children: React.ReactNode;
  className?: string;
}) {
  const Icon = severityIcon[severity];
  return (
    <span className={cn("inline-flex items-center gap-1.5 font-semibold", look[severity], className)}>
      <Icon className="size-[1.2em] shrink-0" aria-hidden />
      {children}
    </span>
  );
}
