"use client";

import { Share2, TriangleAlert } from "lucide-react";
import { useSearchParams } from "next/navigation";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import useSWRMutation from "swr/mutation";

import { ApiProblem } from "@/components/api-problem";
import { LanguageSelect } from "@/components/language-select";
import { MicButton } from "@/components/mic-button";
import { NoiseCheck } from "@/components/noise-check";
import { OpenRecalls } from "@/components/recall-card";
import { SelectField } from "@/components/select-field";
import { SendToWorkshop } from "@/components/send-to-workshop";
import { severityIcon } from "@/components/severity";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { Textarea } from "@/components/ui/textarea";
import { WarningLights } from "@/components/warning-lights";
import { useCatalog } from "@/hooks/use-api";
import { useHydrated } from "@/hooks/use-hydrated";
import { useText } from "@/hooks/use-text";
import { money, post, type Severity, type Triage } from "@/lib/api";
import { jobLink } from "@/lib/job-link";
import { useApp } from "@/lib/store";
import { cn } from "@/lib/utils";

type Ask = { text: string; symptoms: string[]; variant_id: string; lang: string };

const banner: Record<Severity, string> = {
  stop: "bg-destructive text-white",
  soon: "bg-marigold text-foreground",
  plan: "bg-secondary text-foreground",
};

export function Owner() {
  const hydrated = useHydrated();
  const t = useText();
  const { lang, variantId, set } = useApp();
  // Set when the owner comes from the service passport of the car.
  const params = useSearchParams();
  const fromPassport = params.get("car");
  const passportId = fromPassport === variantId ? params.get("p") : null;
  const [text, setText] = useState("");
  const [signs, setSigns] = useState<string[]>([]);
  const { data: catalog, error: catalogError, mutate } = useCatalog(lang);
  const linkedCar = catalog?.variants.find((v) => v.id === fromPassport)?.id;
  useEffect(() => {
    if (linkedCar) set({ variantId: linkedCar });
  }, [linkedCar, set]);
  const { data, error, isMutating, trigger, reset } = useSWRMutation(
    "/triage",
    (path: string, { arg }: { arg: Ask }) => post<Triage>(path, arg),
    { throwOnError: false },
  );

  function ask(said: string, symptoms = signs) {
    const clean = said.trim();
    if (!clean && symptoms.length === 0) return;
    setText(clean);
    void trigger({ text: clean, symptoms, variant_id: variantId, lang });
  }

  function toggleSign(id: string) {
    const next = signs.includes(id) ? signs.filter((l) => l !== id) : [...signs, id];
    setSigns(next);
    if (next.length || text.trim()) ask(text, next);
    else reset();
  }

  async function share(result: Triage) {
    const url = jobLink(variantId, result.symptoms, result.dtcs);
    try {
      if (navigator.share) {
        await navigator.share({ title: "Ustaad", url });
        return;
      }
      await navigator.clipboard.writeText(url);
      toast.success(t("linkCopied"));
    } catch (e) {
      if ((e as Error).name !== "AbortError") toast(url);
    }
  }

  if (catalogError && !catalog) {
    return (
      <main className="mx-auto w-full max-w-2xl flex-1 p-6">
        <ApiProblem onRetry={() => mutate()} />
      </main>
    );
  }
  if (!hydrated || !catalog) {
    return (
      <main className="mx-auto w-full max-w-2xl flex-1 p-6">
        <Skeleton className="h-96 w-full" />
      </main>
    );
  }

  return (
    <main lang={lang} className="mx-auto w-full max-w-2xl flex-1 px-5 py-8 sm:px-6 sm:py-12">
      <h1 className="type-wide text-3xl sm:text-5xl">{t("ownerTitle")}</h1>
      <p className="mt-3 text-lg text-muted-foreground">{t("ownerHelp")}</p>

      <form
        className="mt-7 overflow-hidden rounded-xl bg-dado p-5 sm:p-6"
        onSubmit={(e) => {
          e.preventDefault();
          ask(text);
        }}
      >
        <div className="grid grid-cols-2 gap-3 [&_label]:text-white/80">
          <SelectField
            label={t("car")}
            className="max-sm:col-span-2"
            value={variantId}
            options={catalog.variants.map((v) => ({ value: v.id, label: v.name }))}
            onChange={(id) => {
              set({ variantId: id });
              setSigns([]);
              reset();
            }}
          />
          <LanguageSelect className="max-sm:col-span-2" />
        </div>
        <MicButton onText={(said) => ask(said)} className="mt-4 w-full" />
        <div className="mt-3 flex gap-2">
          <Textarea
            value={text}
            onChange={(e) => setText(e.target.value)}
            rows={2}
            maxLength={2000}
            aria-label={t("ownerHelp")}
            placeholder={t("ownerPlaceholder")}
            className="resize-none bg-card text-base md:text-base"
          />
          <Button
            type="submit"
            variant="secondary"
            disabled={isMutating || !text.trim()}
            className="h-auto px-5 text-base"
          >
            {t("ask")}
          </Button>
        </div>
      </form>

      <OpenRecalls className="mt-6" variantId={variantId} passportId={passportId} />

      <WarningLights
        className="mt-6"
        known={catalog.variants.find((v) => v.id === variantId)?.symptoms ?? []}
        chosen={signs}
        onToggle={toggleSign}
      />
      <NoiseCheck
        className="mt-4"
        known={catalog.variants.find((v) => v.id === variantId)?.symptoms ?? []}
        onSymptom={(id) => !signs.includes(id) && toggleSign(id)}
      />
      {signs.length > 0 && (
        <p className="mt-4 text-lg">
          {t("reported")}:{" "}
          {signs.map((id) => catalog.symptoms.find((s) => s.id === id)?.name ?? id).join(", ")}
        </p>
      )}

      <div aria-live="polite" className="mt-8">
        {isMutating && <Skeleton className="h-40 w-full" />}
        {!isMutating && Boolean(error) && <ApiProblem onRetry={() => ask(text)} />}
        {!isMutating && data && !data.understood && (
          <p className="text-lg font-semibold">{t("ownerNotUnderstood")}</p>
        )}
        {!isMutating && data?.understood && data.urgency && (
          <Answer
            result={data}
            urgency={data.urgency}
            variantId={variantId}
            passportId={passportId}
            onShare={() => share(data)}
          />
        )}
      </div>
    </main>
  );
}

function Answer({
  result,
  urgency,
  variantId,
  passportId,
  onShare,
}: {
  result: Triage;
  urgency: Severity;
  variantId: string;
  passportId: string | null;
  onShare: () => void;
}) {
  const t = useText();
  const Icon = severityIcon[urgency];
  return (
    <article>
      <div className={cn("rounded-xl p-6", banner[urgency])}>
        <h2 className="type-wide flex items-center gap-3 text-2xl sm:text-4xl">
          <Icon className="size-9 shrink-0" aria-hidden />
          {t(urgency)}
        </h2>
        <p className="mt-2 text-lg">{t(`${urgency}Help`)}</p>
        {result.high_voltage && (
          <p className="mt-2 flex items-center gap-2 text-lg font-semibold">
            <TriangleAlert className="size-5 shrink-0" aria-hidden />
            {t("hvHelp")}
          </p>
        )}
      </div>

      <section className="mt-7">
        <h3 className="text-sm text-muted-foreground">{t("mayBe")}</h3>
        <ul className="mt-1 divide-y divide-border">
          {result.causes.map((c) => (
            <li key={c.fault_id} className="py-3">
              <p className="text-lg font-semibold">{c.name}</p>
              <p>{c.explanation}</p>
            </li>
          ))}
        </ul>
      </section>

      {result.cost_low !== null && result.cost_high !== null && (
        <section className="mt-5">
          <h3 className="text-sm text-muted-foreground">{t("cost")}</h3>
          <p className="text-2xl font-semibold">
            {result.cost_low === result.cost_high
              ? money(result.cost_low)
              : `${money(result.cost_low)} to ${money(result.cost_high)}`}
          </p>
          <p className="text-sm text-muted-foreground">{t("illustrative")}</p>
        </section>
      )}

      <section className="mt-8 rounded-xl bg-card p-5 ring-1 ring-border sm:p-6">
        <h3 className="text-xl font-semibold">{t("bookTitle")}</h3>
        <p className="mt-1">{t("bookHelp")}</p>
        <SendToWorkshop
          className="mt-4"
          variantId={variantId}
          symptoms={result.symptoms}
          dtcs={result.dtcs}
          passportId={passportId}
        />
        <Button variant="ghost" className="mt-2 h-12 w-full text-base" onClick={onShare}>
          <Share2 aria-hidden />
          {t("sendWorkshop")}
        </Button>
      </section>
      <p className="mt-4 text-muted-foreground">{t("notDiagnosis")}</p>
    </article>
  );
}
