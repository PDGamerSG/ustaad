"use client";

import { Input } from "@/components/ui/input";
import { useText } from "@/hooks/use-text";
import { useApp } from "@/lib/store";

const MAX_DIGITS = 6;

/** Optional. A reading that goes backwards later shows up in the service passport. */
export function Odometer() {
  const t = useText();
  const { odometer, set } = useApp();
  return (
    <div className="grid gap-1">
      <label htmlFor="odometer" className="text-white/85">
        {t("odometer")}
      </label>
      <Input
        id="odometer"
        inputMode="numeric"
        autoComplete="off"
        value={odometer}
        onChange={(e) => set({ odometer: e.target.value.replace(/\D/g, "").slice(0, MAX_DIGITS) })}
        className="h-12 bg-card text-lg md:text-lg"
      />
    </div>
  );
}
