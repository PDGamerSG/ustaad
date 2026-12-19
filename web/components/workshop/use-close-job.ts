"use client";

import { useState } from "react";
import { toast } from "sonner";

import { useSignIn } from "@/components/workshop/sign-in";
import { useText } from "@/hooks/use-text";
import { ApiError, type Outcome, post } from "@/lib/api";
import { useApp } from "@/lib/store";

const MAX_MINUTES = 10_000;

export function useCloseJob() {
  const t = useText();
  const ensureSignedIn = useSignIn();
  const [busy, setBusy] = useState(false);

  async function save(outcome: Outcome, faultId: string | null) {
    const s = useApp.getState();
    const minutes = s.startedAt ? Math.round((Date.now() - s.startedAt) / 60_000) : 0;
    const saved = await post<{ fixed_before: number; passport_id: string }>("/cases", {
      variant_id: s.variantId,
      symptoms: s.symptoms,
      dtcs: s.dtcs,
      fault_id: faultId,
      outcome,
      minutes: Math.min(minutes, MAX_MINUTES),
      odometer_km: s.odometer ? Number(s.odometer) : null,
      passport_id: s.passportId,
    });
    s.set({
      stage: "closed",
      fixedBefore: outcome === "fixed" ? saved.fixed_before : null,
      passportId: saved.passport_id,
    });
  }

  async function close(outcome: Outcome, faultId: string | null) {
    if (!(await ensureSignedIn())) return;
    setBusy(true);
    try {
      try {
        await save(outcome, faultId);
      } catch (error) {
        // The session can end while a job is open. Ask for the code and try once more.
        if (!(error instanceof ApiError && error.status === 401)) throw error;
        if (await ensureSignedIn(true)) await save(outcome, faultId);
      }
    } catch {
      toast.error(t("apiDown"));
    } finally {
      setBusy(false);
    }
  }

  return { close, busy };
}
