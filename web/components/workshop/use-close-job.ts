"use client";

import { useState } from "react";
import { toast } from "sonner";

import { useText } from "@/hooks/use-text";
import { type Outcome, post } from "@/lib/api";
import { useApp } from "@/lib/store";

const MAX_MINUTES = 10_000;

export function useCloseJob() {
  const t = useText();
  const [busy, setBusy] = useState(false);

  async function close(outcome: Outcome, faultId: string | null) {
    const s = useApp.getState();
    const minutes = s.startedAt ? Math.round((Date.now() - s.startedAt) / 60_000) : 0;
    setBusy(true);
    try {
      const saved = await post<{ fixed_before: number }>("/cases", {
        variant_id: s.variantId,
        workshop_id: s.workshopId,
        symptoms: s.symptoms,
        dtcs: s.dtcs,
        fault_id: faultId,
        outcome,
        minutes: Math.min(minutes, MAX_MINUTES),
      });
      s.set({ stage: "closed", fixedBefore: outcome === "fixed" ? saved.fixed_before : null });
    } catch {
      toast.error(t("apiDown"));
    } finally {
      setBusy(false);
    }
  }

  return { close, busy };
}
