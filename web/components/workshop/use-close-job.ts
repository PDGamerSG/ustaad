"use client";

import { useState } from "react";
import { toast } from "sonner";

import { useSignIn } from "@/components/workshop/sign-in";
import { useText } from "@/hooks/use-text";
import { ApiError, get, type Health, isUnreachable, type Outcome, post } from "@/lib/api";
import { useNetwork } from "@/lib/offline";
import { queueJob } from "@/lib/outbox";
import { useApp } from "@/lib/store";

const MAX_MINUTES = 10_000;

function jobBody(outcome: Outcome, faultId: string | null) {
  const s = useApp.getState();
  const minutes = s.startedAt ? Math.round((Date.now() - s.startedAt) / 60_000) : 0;
  return {
    id: crypto.randomUUID(),
    closed_at: new Date().toISOString(),
    variant_id: s.variantId,
    symptoms: s.symptoms,
    dtcs: s.dtcs,
    fault_id: faultId,
    outcome,
    minutes: Math.min(minutes, MAX_MINUTES),
    odometer_km: s.odometer ? Number(s.odometer) : null,
    passport_id: s.passportId,
    mechanic_id: (s.crew[s.workshopId] ?? []).find((p) => p.id === s.mechanicId)?.id ?? null,
  };
}

/** Asks the API itself, because a phone can have a signal and still reach nothing. */
async function reachable(): Promise<boolean> {
  try {
    await get<Health>("/health");
    return !useNetwork.getState().offline;
  } catch {
    return false;
  }
}

export function useCloseJob() {
  const t = useText();
  const ensureSignedIn = useSignIn();
  const [busy, setBusy] = useState(false);

  async function close(outcome: Outcome, faultId: string | null) {
    const { set, workshopId } = useApp.getState();
    const body = jobBody(outcome, faultId);

    function keepForLater() {
      queueJob({ workshopId, body });
      set({ stage: "closed", fixedBefore: null, passportId: null, queued: true });
    }

    async function save() {
      const saved = await post<{ fixed_before: number; passport_id: string }>("/cases", body);
      set({
        stage: "closed",
        fixedBefore: outcome === "fixed" ? saved.fixed_before : null,
        passportId: saved.passport_id,
        queued: false,
      });
    }

    setBusy(true);
    try {
      if (!(await reachable())) return keepForLater();
      if (!(await ensureSignedIn())) return;
      try {
        await save();
      } catch (error) {
        if (isUnreachable(error)) return keepForLater();
        // The session can end while a job is open. Ask for the code and try once more.
        if (!(error instanceof ApiError && error.status === 401)) throw error;
        if (await ensureSignedIn(true)) await save();
      }
    } catch {
      toast.error(t("apiDown"));
    } finally {
      setBusy(false);
    }
  }

  return { close, busy };
}
