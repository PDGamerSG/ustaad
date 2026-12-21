"use client";

import { ClipboardCopy, OctagonAlert, Wrench } from "lucide-react";
import { toast } from "sonner";

import { SeverityLabel } from "@/components/severity";
import { Button } from "@/components/ui/button";
import { Odometer } from "@/components/workshop/odometer";
import { PersonField } from "@/components/workshop/person";
import { useCloseJob } from "@/components/workshop/use-close-job";
import { useCatalog } from "@/hooks/use-api";
import { useText } from "@/hooks/use-text";
import type { Candidate, Diagnosis, Sign } from "@/lib/api";
import { useApp } from "@/lib/store";

export function Found({ candidate, also }: { candidate: Candidate; also: Sign[] }) {
  const t = useText();
  const set = useApp((s) => s.set);
  const fits = candidate.reasons.filter((r) => r.supports);
  const against = candidate.reasons.filter((r) => !r.supports);
  return (
    <>
      <div className="flex-1 px-5 pt-7 pb-6 sm:px-8 sm:pt-10" aria-live="polite">
        <p className="text-muted-foreground">{t("found")}</p>
        <h1 className="type-wide mt-1 text-3xl sm:text-5xl">{candidate.name}</h1>
        <SeverityLabel severity={candidate.severity} className="mt-4 text-lg">
          {t(candidate.severity)}
        </SeverityLabel>
        {also.length > 0 && (
          <section role="alert" className="mt-6 max-w-prose rounded-xl bg-destructive p-5 text-white">
            <h2 className="flex items-center gap-3 text-xl font-bold">
              <OctagonAlert className="size-6 shrink-0" aria-hidden />
              {t("alsoTitle")}
            </h2>
            <ul className="mt-2 text-lg font-semibold">
              {also.map((s) => (
                <li key={s.id}>{s.label}</li>
              ))}
            </ul>
            <p className="mt-2 text-lg">{t("alsoHelp")}</p>
          </section>
        )}
        <Reasons title={t("because")} items={fits.map((r) => r.label)} />
        {against.length > 0 && (
          <Reasons title={t("against")} items={against.map((r) => r.label)} />
        )}
      </div>
      <div className="sticky bottom-0 z-10 grid bg-dado p-4 sm:p-8">
        <button
          type="button"
          onClick={() => set({ stage: "repair", safety: [], also })}
          className="flex min-h-16 items-center justify-center gap-3 rounded-xl bg-marigold px-6 text-lg font-semibold outline-none focus-visible:outline-3 focus-visible:outline-offset-3 focus-visible:outline-white active:scale-[0.98]"
        >
          <Wrench className="size-5" aria-hidden />
          {t("showRepair")}
        </button>
      </div>
    </>
  );
}

function Reasons({ title, items }: { title: string; items: string[] }) {
  return (
    <section className="mt-6 max-w-prose">
      <h2 className="text-sm text-muted-foreground">{title}</h2>
      <ul className="mt-1 divide-y divide-border">
        {items.map((item) => (
          <li key={item} className="py-2">
            {item}
          </li>
        ))}
      </ul>
    </section>
  );
}

export function Handover({ diagnosis }: { diagnosis: Diagnosis }) {
  const t = useText();
  const { variantId, symptoms, dtcs, answers } = useApp();
  const { data: catalog } = useCatalog("en");
  const { close, busy } = useCloseJob();

  async function copy() {
    const name = (id: string) => catalog?.symptoms.find((s) => s.id === id)?.name ?? id;
    const card = [
      `Car: ${catalog?.variants.find((v) => v.id === variantId)?.name ?? variantId}`,
      `Reported: ${symptoms.map(name).join(", ") || "none"}`,
      `Fault codes: ${dtcs.join(", ") || "none"}`,
      "Checks:",
      ...answers.map((a) => `- ${a.ask_en} ${a.result === "skip" ? "not checked" : a.result}${a.byCar ? " (measured by the car)" : ""}`),
      "Still possible:",
      ...diagnosis.candidates
        .slice(0, 3)
        .map((c) => `- ${c.fault_id.replaceAll("_", " ")} (${Math.round(c.probability * 100)}%)`),
    ].join("\n");
    try {
      await navigator.clipboard.writeText(card);
      toast.success(t("copied"));
    } catch {
      toast(card);
    }
  }

  return (
    <>
      <div className="flex-1 px-5 pt-7 pb-6 sm:px-8 sm:pt-10" aria-live="polite">
        <h1 className="type-wide text-3xl sm:text-4xl">{t("handoverTitle")}</h1>
        <p className="mt-3 max-w-prose text-lg text-muted-foreground">{t("handoverHelp")}</p>
      </div>
      <div className="sticky bottom-0 z-10 grid gap-3 bg-dado p-4 sm:p-8">
        <Button
          onClick={copy}
          className="min-h-16 rounded-xl bg-marigold text-lg font-semibold text-foreground hover:bg-marigold/90"
        >
          <ClipboardCopy className="size-5" aria-hidden />
          {t("copyCard")}
        </Button>
        <PersonField />
        <Odometer />
        <Button
          variant="secondary"
          disabled={busy}
          onClick={() => close("handover", null)}
          className="min-h-14 bg-white text-lg font-semibold hover:bg-white/90"
        >
          {t("closeHandover")}
        </Button>
      </div>
    </>
  );
}
