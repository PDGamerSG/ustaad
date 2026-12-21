"use client";

import { BadgeCheck, CircleHelp, FileText, Printer, TriangleAlert, Wrench } from "lucide-react";
import Link from "next/link";
import useSWR from "swr";

import { ApiProblem } from "@/components/api-problem";
import { LanguageSelect } from "@/components/language-select";
import { OpenRecalls } from "@/components/recall-card";
import { Button, buttonVariants } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { useHydrated } from "@/hooks/use-hydrated";
import { useText } from "@/hooks/use-text";
import { ApiError, get, type Passport as PassportData } from "@/lib/api";
import { nextJobLink } from "@/lib/job-link";
import { useApp } from "@/lib/store";
import { cn } from "@/lib/utils";

const km = (n: number) => `${n.toLocaleString("en-IN")} km`;

export function Passport({ id }: { id: string }) {
  const hydrated = useHydrated();
  const t = useText();
  const lang = useApp((s) => s.lang);
  const { data, error, mutate } = useSWR<PassportData>(
    hydrated ? `/passports/${encodeURIComponent(id)}?lang=${lang}` : null,
    get,
    { keepPreviousData: true, shouldRetryOnError: false },
  );

  if (error && !data) {
    const missing = error instanceof ApiError && error.status === 404;
    return (
      <main lang={lang} className="mx-auto w-full max-w-3xl flex-1 px-5 py-10">
        {missing ? (
          <h1 className="type-wide text-3xl">{t("passportMissing")}</h1>
        ) : (
          <ApiProblem onRetry={() => mutate()} />
        )}
      </main>
    );
  }
  if (!data) {
    return (
      <main className="mx-auto w-full max-w-3xl flex-1 space-y-4 px-5 py-10">
        <Skeleton className="h-12 w-2/3" />
        <Skeleton className="h-64 w-full" />
      </main>
    );
  }

  const date = (iso: string) =>
    new Date(iso).toLocaleDateString(`${lang === "od" ? "or" : lang}-IN`, {
      day: "numeric",
      month: "short",
      year: "numeric",
    });
  return (
    <main lang={lang} className="mx-auto w-full max-w-3xl flex-1 px-5 py-8 sm:py-12">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="text-muted-foreground">{t("passport")}</p>
          <h1 className="type-wide mt-1 text-3xl sm:text-5xl">{data.car}</h1>
        </div>
        <LanguageSelect className="w-40 print:hidden" />
      </div>

      <Verdict data={data} />

      <OpenRecalls
        className="mt-6 print:hidden"
        variantId={data.variant_id}
        passportId={data.id}
      />

      {data.recalls_done.length > 0 && (
        <section className="mt-10">
          <h2 className="text-2xl font-bold">{t("recalls")}</h2>
          <ul className="mt-2 divide-y divide-border border-y border-border">
            {data.recalls_done.map((r) => (
              <li key={r.id} className="py-3">
                <p className="text-lg font-semibold">{r.fault}</p>
                <p className="font-semibold text-dado">
                  {t(r.result === "done" ? "recallResultDone" : "recallResultOther")}
                </p>
                <p className="text-muted-foreground">
                  {r.workshop}, {date(r.date)}
                </p>
              </li>
            ))}
          </ul>
        </section>
      )}

      {data.jobs.length > 0 && (
        <h2 className="mt-10 text-2xl font-bold">{t("passportJobs")}</h2>
      )}
      <ol className="mt-2">
        {data.jobs.map((job) => {
          const drop = data.odometer_drops.find((d) => d.case_id === job.id);
          return (
            <li key={job.id} className="grid gap-x-6 border-t border-border py-4 sm:grid-cols-[9rem_1fr]">
              <div className="text-muted-foreground">
                <time dateTime={job.date}>
                  {date(job.date)}
                </time>
                {job.odometer_km !== null && (
                  <p className={cn("tabular-nums", drop && "font-semibold text-destructive")}>
                    {km(job.odometer_km)}
                  </p>
                )}
              </div>
              <div>
                <p className="text-lg font-semibold">{job.fault ?? t("jobUnknown")}</p>
                <p className={cn("font-semibold", job.outcome === "fixed" ? "text-dado" : "text-destructive")}>
                  {t(
                    job.outcome === "fixed"
                      ? "jobFixed"
                      : job.outcome === "not_fixed"
                        ? "jobNotFixed"
                        : "jobHotline",
                  )}
                </p>
                {job.parts.length > 0 && (
                  <p className="mt-1">
                    {t("parts")}: {job.parts.join(", ")}
                  </p>
                )}
                <p className="text-muted-foreground">
                  {job.workshop}, {job.region}
                </p>
              </div>
            </li>
          );
        })}
      </ol>

      <div className="mt-8 flex flex-wrap gap-3 print:hidden">
        <Link
          href={`/owner?${new URLSearchParams({ car: data.variant_id, p: data.id })}`}
          className={cn(buttonVariants(), "h-12 px-5 text-base")}
        >
          <CircleHelp aria-hidden />
          {t("passportProblem")}
        </Link>
        <Link
          href={nextJobLink(data.variant_id, data.id)}
          className={cn(buttonVariants({ variant: "outline" }), "h-12 px-5 text-base")}
        >
          <Wrench aria-hidden />
          {t("passportNewJob")}
        </Link>
        <Button variant="outline" className="h-12 px-5 text-base" onClick={() => window.print()}>
          <Printer aria-hidden />
          {t("print")}
        </Button>
      </div>
      <p className="mt-6 max-w-prose text-muted-foreground">{t("passportNote")}</p>
    </main>
  );
}

function Verdict({ data }: { data: PassportData }) {
  const t = useText();
  const clear = data.status === "clear";
  const empty = data.status === "empty";
  const Icon = clear ? BadgeCheck : empty ? FileText : TriangleAlert;
  const problems = [
    ...data.recalls.map((r) => t("recallNotDone", { name: r.fault })),
    ...data.odometer_drops.map((d) =>
      t("odometerDrop", { before: km(d.before_km), after: km(d.after_km) }),
    ),
    ...data.open_faults.map((name) => t("stillOpen", { name })),
    ...data.open_signs.map((name) => t("signOpen", { name })),
    ...(data.unexplained ? [t("notExplained")] : []),
  ];
  return (
    <section
      className={cn(
        "mt-7 rounded-xl p-6",
        clear
          ? "bg-dado text-white"
          : empty
            ? "bg-card ring-1 ring-border"
            : "bg-marigold text-foreground",
      )}
    >
      <h2 className="type-wide flex items-center gap-3 text-2xl sm:text-3xl">
        <Icon className="size-8 shrink-0" aria-hidden />
        {t(clear ? "passportClear" : empty ? "passportEmpty" : "passportCheck")}
      </h2>
      {!empty && (
        <p className="mt-2 text-lg">{t("passportCount", { n: data.confirmed_repairs })}</p>
      )}
      {problems.length > 0 && (
        <ul className="mt-3 list-disc space-y-1 pl-5 text-lg">
          {problems.map((p) => (
            <li key={p}>{p}</li>
          ))}
        </ul>
      )}
    </section>
  );
}
