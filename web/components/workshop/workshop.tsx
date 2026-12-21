"use client";

import { CircleCheckBig } from "lucide-react";
import { useRouter, useSearchParams } from "next/navigation";
import { QRCodeSVG } from "qrcode.react";
import { useEffect } from "react";
import useSWR from "swr";

import { ApiProblem } from "@/components/api-problem";
import { LanguageSelect } from "@/components/language-select";
import { SelectField } from "@/components/select-field";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { Complaint } from "@/components/workshop/complaint";
import { JobCard } from "@/components/workshop/job-card";
import { NetworkBar } from "@/components/workshop/network-bar";
import { Notices } from "@/components/workshop/notices";
import { JoinWorkshop } from "@/components/workshop/person";
import { Question } from "@/components/workshop/question";
import { Repair } from "@/components/workshop/repair";
import { Found, Handover } from "@/components/workshop/result";
import { SignInDialog } from "@/components/workshop/sign-in";
import { useCatalog } from "@/hooks/use-api";
import { useHydrated } from "@/hooks/use-hydrated";
import { useText } from "@/hooks/use-text";
import { type Catalog, type Diagnosis, postKey } from "@/lib/api";
import { readJobLink } from "@/lib/job-link";
import { useApp } from "@/lib/store";
import { cn } from "@/lib/utils";

/** Opens a job from a link that an owner or a car shared. */
function useSharedJob(catalog?: Catalog) {
  const params = useSearchParams();
  const router = useRouter();
  useEffect(() => {
    const job = catalog && readJobLink(params, catalog);
    if (!job) return;
    const { newJob, set } = useApp.getState();
    newJob();
    set(job);
    router.replace("/workshop");
  }, [catalog, params, router]);
}

export function Workshop() {
  const hydrated = useHydrated();
  const t = useText();
  const app = useApp();
  const { lang, variantId, workshopId, symptoms, dtcs, answers, stage, set } = app;
  const { data: catalog, error: catalogError, mutate: retryCatalog } = useCatalog(lang);
  useSharedJob(hydrated ? catalog : undefined);

  const started =
    symptoms.length + dtcs.length > 0 || answers.some((a) => a.result === "yes");
  const {
    data: diagnosis,
    error,
    isLoading,
    mutate: retry,
  } = useSWR<Diagnosis>(
    hydrated && started
      ? [
          "/diagnose",
          {
            variant_id: variantId,
            symptoms,
            dtcs,
            answers: answers.map(({ check_id, result, byCar = false }) => ({
              check_id,
              result,
              by_car: byCar,
            })),
            lang,
          },
        ]
      : null,
    postKey,
    { revalidateOnFocus: false, keepPreviousData: true },
  );

  // Each new screen starts at the top. Otherwise a phone stays where the last button was.
  const checkId = diagnosis?.next_check?.id;
  useEffect(() => {
    window.scrollTo({ top: 0 });
  }, [stage, checkId]);

  if (catalogError && !catalog) {
    return (
      <main className="mx-auto w-full max-w-6xl flex-1 p-6">
        <ApiProblem onRetry={() => retryCatalog()} />
      </main>
    );
  }
  if (!hydrated || !catalog) {
    return (
      <main className="mx-auto w-full max-w-6xl flex-1 space-y-4 p-6">
        <Skeleton className="h-11 w-full" />
        <Skeleton className="h-[70vh] w-full" />
      </main>
    );
  }

  const top = diagnosis?.candidates[0];

  function screen() {
    if (stage === "closed") return <Closed />;
    if (stage === "complaint" || !started) return <Complaint catalog={catalog!} />;
    if (error) {
      return (
        <div className="flex-1 px-5 sm:px-8">
          <ApiProblem onRetry={() => retry()} />
        </div>
      );
    }
    if (!diagnosis) return <Skeleton className="m-8 h-64 flex-1" />;
    if (stage === "repair" && top) return <Repair candidate={top} />;
    if (diagnosis.next_check) return <Question check={diagnosis.next_check} busy={isLoading} />;
    if (diagnosis.status === "diagnosed" && top) {
      return <Found candidate={top} also={diagnosis.also_check} />;
    }
    return <Handover diagnosis={diagnosis} />;
  }

  return (
    <main lang={lang} className="mx-auto flex w-full max-w-6xl flex-1 flex-col lg:px-6 lg:py-6">
      <NetworkBar />
      <JoinWorkshop
        workshopName={catalog.workshops.find((w) => w.id === workshopId)?.name ?? ""}
      />
      {/* On a phone the pickers leave the screen once the checks begin. */}
      <div
        className={cn(
          "grid grid-cols-2 gap-3 px-5 pt-5 sm:px-8 lg:grid-cols-4 lg:px-0 lg:pt-0 lg:pb-5",
          started && stage !== "complaint" && "max-lg:hidden",
        )}
      >
        <SelectField
          label={t("car")}
          className="col-span-2"
          value={variantId}
          options={catalog.variants.map((v) => ({ value: v.id, label: v.name }))}
          onChange={(id) => {
            app.newJob();
            set({ variantId: id });
          }}
        />
        <SelectField
          label={t("workshop")}
          value={workshopId}
          options={catalog.workshops.map((w) => ({ value: w.id, label: w.name }))}
          onChange={(id) => set({ workshopId: id, mechanicId: null })}
        />
        <LanguageSelect />
      </div>

      {/* The wall: what to read above the line, what to press below it. */}
      <div className="grid flex-1 lg:grid-cols-[1.45fr_1fr] lg:overflow-hidden lg:rounded-xl lg:ring-1 lg:ring-border">
        <div className="flex min-h-[calc(100svh-3.5rem)] flex-col lg:min-h-[40rem]">
          {(stage === "checks" || stage === "repair") && (
            <Notices
              notices={(diagnosis?.notices ?? []).filter(
                (n) => stage === "checks" || n.fault_id === top?.fault_id,
              )}
            />
          )}
          {screen()}
        </div>
        <JobCard catalog={catalog} diagnosis={started ? diagnosis : undefined} />
      </div>
      <SignInDialog
        workshopName={catalog.workshops.find((w) => w.id === workshopId)?.name ?? ""}
      />
    </main>
  );
}

function Closed() {
  const t = useText();
  const { fixedBefore, passportId, queued, also, newJob, checkAlso } = useApp();
  const link = passportId && `${location.origin}/passport/${passportId}`;
  return (
    <>
      <div className="flex-1 px-5 pt-7 pb-6 sm:px-8 sm:pt-10" role="status">
        <h1 className="type-wide flex items-center gap-3 text-3xl sm:text-4xl">
          <CircleCheckBig className="size-9 shrink-0 text-dado" aria-hidden />
          {t(queued ? "savedHere" : "saved")}
        </h1>
        <p className="mt-4 max-w-prose text-lg">
          {queued
            ? t("savedHereHelp")
            : fixedBefore
              ? t("savedCount", { n: fixedBefore })
              : t("savedOther")}
        </p>
        {also.length > 0 && (
          <section className="mt-7 max-w-prose rounded-xl bg-destructive p-5 text-white">
            <h2 className="text-xl font-bold">{t("alsoTitle")}</h2>
            <p className="mt-1 text-lg">{also.map((s) => s.label).join(", ")}</p>
          </section>
        )}
        {link && (
          <a
            href={link}
            className="mt-7 flex max-w-prose items-center gap-5 rounded-xl bg-card p-5 ring-1 ring-border outline-none hover:ring-dado focus-visible:outline-3 focus-visible:outline-ring"
          >
            <QRCodeSVG value={link} size={128} title={t("passport")} className="shrink-0" />
            <span>
              <span className="block text-xl font-semibold">{t("passport")}</span>
              <span className="mt-1 block">{t("passportGive")}</span>
            </span>
          </a>
        )}
      </div>
      <div className="grid gap-3 bg-dado p-5 sm:p-8">
        {also.length > 0 && (
          <Button
            onClick={checkAlso}
            className="min-h-16 rounded-xl bg-marigold text-lg font-semibold text-foreground hover:bg-marigold/90"
          >
            {t("alsoStart")}
          </Button>
        )}
        <Button
          onClick={newJob}
          className={cn(
            "min-h-16 rounded-xl text-lg font-semibold",
            also.length > 0
              ? "bg-white/15 text-white hover:bg-white/25"
              : "bg-marigold text-foreground hover:bg-marigold/90",
          )}
        >
          {t("newJob")}
        </Button>
      </div>
    </>
  );
}
