"use client";

import { ShieldAlert, TriangleAlert } from "lucide-react";

import { SendToWorkshop } from "@/components/send-to-workshop";
import { SeverityLabel } from "@/components/severity";
import { useRecalls } from "@/hooks/use-recalls";
import { useText } from "@/hooks/use-text";
import type { Recall } from "@/lib/api";
import { useApp } from "@/lib/store";
import { month } from "@/lib/time";
import { cn } from "@/lib/utils";

/** True if a person must compare the build month before the recall counts for this car. */
export const hasMonths = (r: Recall) => r.built_from !== null || r.built_to !== null;

type Props = { recall: Recall; children?: React.ReactNode; className?: string };

/** One recall: what to do, how soon, and for which cars. */
export function RecallCard({ recall, children, className }: Props) {
  const t = useText();
  const lang = useApp((s) => s.lang);
  const from = recall.built_from && month(recall.built_from, lang);
  const to = recall.built_to && month(recall.built_to, lang);
  return (
    <article
      className={cn("rounded-xl border-2 border-dado bg-card p-5 text-foreground", className)}
    >
      <p className="flex items-center gap-2 text-muted-foreground">
        <ShieldAlert className="size-5 shrink-0 text-dado" aria-hidden />
        {t("recall")}
      </p>
      <h3 className="mt-1 text-xl font-bold">{recall.message}</h3>
      <SeverityLabel severity={recall.severity} className="mt-2 text-lg">
        {t(recall.severity)}
      </SeverityLabel>
      {recall.high_voltage && (
        <p className="mt-2 flex items-center gap-2 font-semibold text-destructive">
          <TriangleAlert className="size-5 shrink-0" aria-hidden />
          {t("hvHelp")}
        </p>
      )}
      <p className="mt-2">
        {from && to
          ? t("recallBetween", { from, to })
          : from
            ? t("recallFrom", { from })
            : to
              ? t("recallTo", { to })
              : t("recallAll")}{" "}
        {hasMonths(recall) && t("recallCompare")}
      </p>
      {children}
    </article>
  );
}

/** For the person with the car: every open recall, and a way to a workshop. */
export function OpenRecalls({
  variantId,
  passportId = null,
  className,
}: {
  variantId: string;
  passportId?: string | null;
  className?: string;
}) {
  const t = useText();
  const { recalls } = useRecalls({ variantId, passportId });
  if (recalls.length === 0) return null;
  return (
    <section aria-label={t("recall")} className={cn("grid gap-4", className)}>
      {recalls.map((r) => (
        <RecallCard key={r.id} recall={r}>
          <p className="mt-2 font-semibold">{t("recallFree")}</p>
          <SendToWorkshop
            className="mt-4"
            variantId={variantId}
            symptoms={[]}
            dtcs={[]}
            passportId={passportId}
            recallId={r.id}
          />
        </RecallCard>
      ))}
    </section>
  );
}
