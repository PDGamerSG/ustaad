"use client";

import { ArrowRight, CloudCheck, GraduationCap, Plus, X } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { toast } from "sonner";

import { MicButton } from "@/components/mic-button";
import { NoiseCheck } from "@/components/noise-check";
import { SelectField } from "@/components/select-field";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { WarningLights } from "@/components/warning-lights";
import { Incoming } from "@/components/workshop/incoming";
import { useText } from "@/hooks/use-text";
import { type Catalog, post, type Understanding } from "@/lib/api";
import { useNetwork } from "@/lib/offline";
import { WorkshopRecalls } from "@/components/workshop/recalls";
import { useApp } from "@/lib/store";

const EXAMPLES: { variantId: string; text: Record<string, string> }[] = [
  {
    variantId: "kiger-10t",
    text: {
      en: "No pickup, whistling sound, code P0299",
      hi: "पिकअप नहीं है, सीटी की आवाज़ आती है, कोड P0299",
      ta: "பிக்கப் இல்லை, விசில் சத்தம் வருது, கோட் P0299",
    },
  },
  {
    variantId: "triber-10",
    text: {
      en: "Engine overheating and coolant level keeps dropping",
      hi: "इंजन गरम हो रहा है और कूलेंट कम हो जाता है",
      ta: "இன்ஜின் சூடாகிறது, கூலன்ட் குறைகிறது",
    },
  },
  {
    variantId: "kiger-ev",
    text: {
      en: "Car does not go to READY, code P0A0A",
      hi: "गाड़ी READY नहीं होती, कोड P0A0A",
      ta: "வண்டி READY ஆகவில்லை, கோட் P0A0A",
    },
  },
];

export function Complaint({ catalog }: { catalog: Catalog }) {
  const t = useText();
  const { lang, variantId, symptoms, dtcs, answers, set, addEvidence } = useApp();
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [missed, setMissed] = useState(false);

  const variant = catalog.variants.find((v) => v.id === variantId);
  const names = new Map(catalog.symptoms.map((s) => [s.id, s.name]));
  const measured = answers.filter((a) => a.byCar);
  const hasEvidence = symptoms.length + dtcs.length + measured.length > 0;

  async function understand(input: string, variant = variantId) {
    const said = input.trim();
    if (!said || busy) return;
    setBusy(true);
    setMissed(false);
    try {
      const heard = await post<Understanding>("/understand", { text: said, variant_id: variant });
      if (heard.symptoms.length + heard.dtcs.length === 0) {
        setText(said);
        setMissed(true);
      } else {
        addEvidence(heard.symptoms, heard.dtcs);
        setText("");
      }
    } catch {
      setText(said);
      toast.error(t("apiDown"));
    } finally {
      setBusy(false);
    }
  }

  function runExample(example: (typeof EXAMPLES)[number]) {
    set({ variantId: example.variantId, symptoms: [], dtcs: [], answers: [], startedAt: null });
    void understand(example.text[lang] ?? example.text.en, example.variantId);
  }

  return (
    <>
      <div className="flex-1 px-5 pt-7 pb-6 sm:px-8 sm:pt-10">
        <h1 className="type-wide text-3xl sm:text-4xl">{t("complaintTitle")}</h1>
        <p className="mt-3 max-w-prose text-lg text-muted-foreground">{t("complaintHelp")}</p>

        {missed && (
          <p role="status" className="mt-5 max-w-prose font-semibold text-destructive">
            {t("nothingUnderstood")}
          </p>
        )}

        {hasEvidence && (
          <section className="mt-6" aria-live="polite">
            <h2 className="text-sm text-muted-foreground">{t("understood")}</h2>
            <ul className="mt-2 flex flex-wrap gap-2">
              {symptoms.map((s) => (
                <Chip
                  key={s}
                  label={names.get(s) ?? s}
                  remove={t("remove")}
                  onRemove={() => set({ symptoms: symptoms.filter((x) => x !== s) })}
                />
              ))}
              {dtcs.map((d) => (
                <Chip
                  key={d}
                  label={d}
                  remove={t("remove")}
                  onRemove={() => set({ dtcs: dtcs.filter((x) => x !== d) })}
                />
              ))}
            </ul>
            {measured.length > 0 && (
              <p className="mt-3 font-semibold text-dado">
                {t("carAnswered", { n: measured.length })}
              </p>
            )}
          </section>
        )}

        <WorkshopRecalls />

        <WarningLights
          className="mt-6"
          known={variant?.symptoms ?? []}
          chosen={symptoms}
          onToggle={(id) =>
            symptoms.includes(id)
              ? set({ symptoms: symptoms.filter((s) => s !== id) })
              : addEvidence([id], [])
          }
        />

        <NoiseCheck
          className="mt-4"
          known={variant?.symptoms ?? []}
          onSymptom={(id) => addEvidence([id], [])}
        />

        <div className="mt-6 grid gap-4 sm:grid-cols-2">
          <SelectField
            label={t("pickSymptom")}
            hideLabel
            value={null}
            placeholder={t("pickSymptom")}
            options={(variant?.symptoms ?? [])
              .filter((id) => !symptoms.includes(id))
              .map((id) => ({ value: id, label: names.get(id) ?? id }))}
            onChange={(id) => addEvidence([id], [])}
          />
          <SelectField
            label={t("faultCode")}
            hideLabel
            value={null}
            placeholder={t("faultCode")}
            options={catalog.dtcs
              .filter((d) => !dtcs.includes(d.code))
              .map((d) => ({ value: d.code, label: `${d.code} ${d.name}` }))}
            onChange={(code) => addEvidence([], [code])}
          />
        </div>

        {!hasEvidence && (
          <section className="mt-7">
            <h2 className="text-sm text-muted-foreground">{t("tryExample")}</h2>
            <ul className="mt-1 divide-y divide-border">
              {EXAMPLES.map((e) => (
                <li key={e.variantId}>
                  <button
                    type="button"
                    onClick={() => runExample(e)}
                    disabled={busy}
                    className="min-h-12 w-full rounded-sm py-2.5 text-left underline-offset-4 outline-none hover:underline focus-visible:outline-2 focus-visible:outline-ring"
                  >
                    {e.text[lang] ?? e.text.en}
                  </button>
                </li>
              ))}
            </ul>
          </section>
        )}

        {!hasEvidence && <Incoming catalog={catalog} />}
        {!hasEvidence && (
          <Link
            href="/practice"
            className="mt-8 inline-flex min-h-11 items-center gap-2 text-lg font-semibold text-dado underline underline-offset-4"
          >
            <GraduationCap className="size-5" aria-hidden />
            {t("practiceTitle")}
          </Link>
        )}
        {!hasEvidence && <OfflineReady />}
      </div>

      <form
        className="sticky bottom-0 z-10 grid gap-3 bg-dado p-4 sm:p-8"
        onSubmit={(e) => {
          e.preventDefault();
          void understand(text);
        }}
      >
        <MicButton onText={understand} />
        <div className="flex gap-2">
          <Textarea
            value={text}
            onChange={(e) => setText(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
                e.preventDefault();
                void understand(text);
              }
            }}
            maxLength={2000}
            rows={1}
            aria-label={t("complaintTitle")}
            placeholder={t("complaintPlaceholder")}
            className="min-h-12 resize-none bg-card py-3 text-base md:text-base"
          />
          <Button
            type="submit"
            variant="secondary"
            disabled={busy || !text.trim()}
            className="h-auto min-h-12 px-4 text-base"
          >
            <Plus aria-hidden />
            {t("add")}
          </Button>
        </div>
        {hasEvidence && (
          <Button
            type="button"
            variant="secondary"
            onClick={() => set({ stage: "checks" })}
            className="min-h-14 bg-white text-lg font-semibold hover:bg-white/90"
          >
            {t("start")}
            <ArrowRight className="size-5" aria-hidden />
          </Button>
        )}
      </form>
    </>
  );
}

/** Tells a mobile workshop that it can leave the network behind. */
function OfflineReady() {
  const t = useText();
  const { offline, madeAt, appKept } = useNetwork();
  if (offline || !madeAt || !appKept) return null;
  return (
    <p className="mt-8 flex items-center gap-2 text-muted-foreground">
      <CloudCheck className="size-5 shrink-0" aria-hidden />
      {t("offlineReady")}
    </p>
  );
}

function Chip({
  label,
  remove,
  onRemove,
}: {
  label: string;
  remove: string;
  onRemove: () => void;
}) {
  return (
    <li className="flex items-center rounded-md bg-card pl-3 ring-1 ring-border">
      {label}
      <button
        type="button"
        onClick={onRemove}
        aria-label={`${remove}: ${label}`}
        className="grid size-10 place-items-center rounded-md outline-none focus-visible:outline-2 focus-visible:outline-ring"
      >
        <X className="size-4" aria-hidden />
      </button>
    </li>
  );
}
