"use client";

import { Check } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { hasMonths, RecallCard } from "@/components/recall-card";
import { Button } from "@/components/ui/button";
import { useSignIn } from "@/components/workshop/sign-in";
import { useRecalls } from "@/hooks/use-recalls";
import { useText } from "@/hooks/use-text";
import { post, type Recall } from "@/lib/api";
import { useApp } from "@/lib/store";

/** Recalls to do while the car is here. The result goes into the service passport. */
export function WorkshopRecalls() {
  const t = useText();
  const { variantId, passportId, set } = useApp();
  const { recalls, refresh } = useRecalls({ variantId, passportId });
  const ensureSignedIn = useSignIn();
  const [busy, setBusy] = useState(false);

  async function settle(recall: Recall, result: "done" | "not_affected") {
    if (!(await ensureSignedIn())) return;
    setBusy(true);
    try {
      const saved = await post<{ passport_id: string }>(`/workshop/recalls/${recall.id}/result`, {
        result,
        passport_id: passportId,
      });
      set({ passportId: saved.passport_id });
      await refresh();
      toast.success(t("recallSaved"));
    } catch {
      toast.error(t("apiDown"));
    } finally {
      setBusy(false);
    }
  }

  return recalls.map((r) => (
    <RecallCard key={r.id} recall={r} className="mt-6">
      {r.parts.length > 0 && (
        <p className="mt-2">
          {t("parts")}: {r.parts.join(", ")}
        </p>
      )}
      <div className="mt-4 flex flex-wrap gap-2">
        <Button
          disabled={busy}
          className="h-12 px-4 text-base font-semibold"
          onClick={() => settle(r, "done")}
        >
          <Check aria-hidden />
          {t("recallDone")}
        </Button>
        {hasMonths(r) && (
          <Button
            variant="outline"
            disabled={busy}
            className="h-12 px-4 text-base"
            onClick={() => settle(r, "not_affected")}
          >
            {t("recallOther")}
          </Button>
        )}
      </div>
    </RecallCard>
  ));
}
