"use client";

import { LoaderCircle, Mic, Square } from "lucide-react";

import { useText } from "@/hooks/use-text";
import { useListen } from "@/hooks/use-voice";
import { cn } from "@/lib/utils";

/** The one marigold control on each screen: press it and talk. */
export function MicButton({
  onText,
  className,
}: {
  onText: (text: string) => void;
  className?: string;
}) {
  const t = useText();
  const { state, toggle } = useListen(onText);
  const label = t(state === "listening" ? "listening" : state === "working" ? "working" : "talk");
  const Icon = state === "listening" ? Square : state === "working" ? LoaderCircle : Mic;
  return (
    <button
      type="button"
      onClick={toggle}
      disabled={state === "working"}
      aria-pressed={state === "listening"}
      className={cn(
        "flex min-h-16 items-center justify-center gap-3 rounded-xl bg-marigold px-6 text-lg font-semibold text-foreground transition-transform duration-100 outline-none focus-visible:outline-3 focus-visible:outline-offset-3 focus-visible:outline-white active:scale-[0.98]",
        state === "listening" && "animate-pulse",
        className,
      )}
    >
      <Icon className={cn("size-6 shrink-0", state === "working" && "animate-spin")} aria-hidden />
      <span aria-live="polite">{label}</span>
    </button>
  );
}
