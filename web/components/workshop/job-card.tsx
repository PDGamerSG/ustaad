"use client";

import NumberFlow from "@number-flow/react";
import { BookCheck, RotateCcw, Undo2 } from "lucide-react";

import { Button } from "@/components/ui/button";
import { useText } from "@/hooks/use-text";
import type { Catalog, Diagnosis } from "@/lib/api";
import { useApp } from "@/lib/store";
import { cn } from "@/lib/utils";

export function JobCard({ catalog, diagnosis }: { catalog: Catalog; diagnosis?: Diagnosis }) {
  const t = useText();
  const { variantId, symptoms, dtcs, answers, stage, passportId, set, newJob } = useApp();
  const names = new Map(catalog.symptoms.map((s) => [s.id, s.name]));
  const asks = new Map(catalog.checks.map((c) => [c.id, c.ask]));
  const reported = [...symptoms.map((s) => names.get(s) ?? s), ...dtcs];
  const rows = diagnosis?.candidates.slice(0, 4) ?? [];

  return (
    <aside className="bg-card p-5 sm:p-7" aria-label={t("jobCard")}>
      <div className="flex items-start justify-between gap-4">
        <div>
          <h2 className="type-wide text-xl">{t("jobCard")}</h2>
          <p className="text-muted-foreground">
            {catalog.variants.find((v) => v.id === variantId)?.name}
          </p>
          {passportId && stage !== "closed" && (
            <a
              href={`/passport/${passportId}`}
              target="_blank"
              rel="noreferrer"
              className="mt-1 flex min-h-11 items-center gap-1.5 font-semibold text-dado underline underline-offset-4 outline-none focus-visible:outline-2 focus-visible:outline-ring"
            >
              <BookCheck className="size-4 shrink-0" aria-hidden />
              {t("passportOpen")}
            </a>
          )}
        </div>
        {(reported.length > 0 || passportId) && (
          <Button variant="outline" className="h-10 text-base" onClick={newJob}>
            <RotateCcw aria-hidden />
            {t("startOver")}
          </Button>
        )}
      </div>

      <section className="mt-6">
        <h3 className="font-semibold">{t("likely")}</h3>
        {rows.length === 0 ? (
          <p className="mt-2 text-muted-foreground">{t("noFaults")}</p>
        ) : (
          <ul className="mt-3 space-y-3.5">
            {rows.map((c, i) => (
              <Row key={c.fault_id} name={c.name} value={c.probability} strong={i === 0} />
            ))}
            {(diagnosis?.unknown_probability ?? 0) >= 0.05 && (
              <Row name={t("notKnown")} value={diagnosis!.unknown_probability} />
            )}
          </ul>
        )}
      </section>

      {reported.length > 0 && (
        <section className="mt-7">
          <h3 className="font-semibold">{t("reported")}</h3>
          <ul className="mt-1 divide-y divide-border">
            {reported.map((r) => (
              <li key={r} className="py-1.5">
                {r}
              </li>
            ))}
          </ul>
        </section>
      )}

      {answers.length > 0 && (
        <section className="mt-7">
          <h3 className="font-semibold">{t("checksDone")}</h3>
          <ol className="mt-1 divide-y divide-border">
            {answers.map((a) => (
              <li key={a.check_id} className="flex justify-between gap-4 py-2">
                <span className="min-w-0">
                  {asks.get(a.check_id) ?? a.ask}
                  {a.byCar && <span className="block text-sm text-dado">{t("byCar")}</span>}
                </span>
                <strong className="shrink-0">{a.result === "skip" ? "?" : t(a.result)}</strong>
              </li>
            ))}
          </ol>
          {stage !== "closed" && (
            <Button
              variant="ghost"
              className="mt-2 -ml-2.5 h-10 text-base"
              onClick={() => set({ answers: answers.slice(0, -1), stage: "checks", safety: [] })}
            >
              <Undo2 aria-hidden />
              {t("undo")}
            </Button>
          )}
        </section>
      )}
    </aside>
  );
}

function Row({ name, value, strong }: { name: string; value: number; strong?: boolean }) {
  return (
    <li>
      <div className="flex items-baseline justify-between gap-4">
        <span className={cn(strong && "font-semibold")}>{name}</span>
        <NumberFlow
          value={value}
          format={{ style: "percent", maximumFractionDigits: 0 }}
          className={cn("tabular-nums", strong && "font-semibold")}
        />
      </div>
      <div className="mt-1 h-2 rounded-r bg-muted" aria-hidden>
        <div
          className={cn(
            "h-full w-full origin-left rounded-r transition-transform duration-300 ease-out",
            strong ? "bg-dado" : "bg-[#7fa698]",
          )}
          style={{ transform: `scaleX(${value})` }}
        />
      </div>
    </li>
  );
}
