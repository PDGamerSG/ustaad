"use client";

import { Send } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { toast } from "sonner";

import { SelectField } from "@/components/select-field";
import { Button } from "@/components/ui/button";
import { useCatalog } from "@/hooks/use-api";
import { useText } from "@/hooks/use-text";
import { ApiError, type Booking, post } from "@/lib/api";
import { useApp } from "@/lib/store";
import { cn } from "@/lib/utils";

type Props = {
  variantId: string;
  symptoms: string[];
  dtcs: string[];
  answers?: { check_id: string; result: string }[];
  passportId?: string | null;
  recallId?: string | null;
  fleetKey?: string | null;
  className?: string;
};

/** Tells a workshop that this car is coming, so that the part can be ready. */
export function SendToWorkshop({
  variantId,
  symptoms,
  dtcs,
  answers = [],
  passportId = null,
  recallId = null,
  fleetKey = null,
  className,
}: Props) {
  const t = useText();
  const router = useRouter();
  const lang = useApp((s) => s.lang);
  const { data: catalog } = useCatalog(lang);
  const [workshop, setWorkshop] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const regions = new Map(catalog?.regions.map((r) => [r.id, r.name]));

  async function send() {
    setBusy(true);
    try {
      const booking = await post<Booking>("/bookings", {
        workshop_id: workshop,
        variant_id: variantId,
        symptoms,
        dtcs,
        answers,
        passport_id: passportId,
        recall_id: recallId,
        fleet_key: fleetKey,
      });
      router.push(`/booking/${booking.id}`);
    } catch (error) {
      const full = error instanceof ApiError && error.status === 429;
      toast.error(t(full ? "bookFull" : "apiDown"));
      setBusy(false);
    }
  }

  return (
    <div className={cn("grid gap-3", className)}>
      <SelectField
        label={t("bookWhere")}
        value={workshop}
        placeholder={t("bookChoose")}
        options={(catalog?.workshops ?? []).map((w) => ({
          value: w.id,
          label: `${w.name}, ${regions.get(w.region) ?? ""}`,
        }))}
        onChange={setWorkshop}
      />
      <Button
        onClick={send}
        disabled={!workshop || busy}
        className="min-h-14 text-lg font-semibold"
      >
        <Send className="size-5" aria-hidden />
        {t("bookSend")}
      </Button>
    </div>
  );
}
