"use client";

import { ArrowRight, CarFront, CircleCheck, Lightbulb } from "lucide-react";
import { useMemo, useState } from "react";
import useSWR from "swr";
import { create } from "zustand";
import { persist } from "zustand/middleware";

import { ApiProblem } from "@/components/api-problem";
import { LanguageSelect } from "@/components/language-select";
import { SelectField } from "@/components/select-field";
import { Skeleton } from "@/components/ui/skeleton";
import { useHydrated } from "@/hooks/use-hydrated";
import { useText } from "@/hooks/use-text";
import { get } from "@/lib/api";
import { type Bundle, type Observations, OfflineEngine } from "@/lib/offline/engine";
import {
  answerOf,
  choices,
  faultChoices,
  judgeChoice,
  makeCar,
  ustaadPath,
  type Verdict,
  type VirtualCar,
} from "@/lib/practice";
import { useApp } from "@/lib/store";
import { cn } from "@/lib/utils";

/** Faults that this phone's owner has named correctly, by car. It stays on the phone. */
const useProgress = create<{ solved: Record<string, string[]> }>()(
  persist(() => ({ solved: {} }), { name: "ustaad-practice" }),
);

type Round = {
  car: VirtualCar;
  observations: Observations;
  options: string[];
  verdicts: Verdict[];
  /** Names to choose from, once the learner wants to name the fault. */
  names: { id: string; name: string }[] | null;
  named: string | null;
};

const primary =
  "flex min-h-16 items-center justify-center gap-3 rounded-xl bg-marigold px-6 text-lg font-semibold outline-none focus-visible:outline-3 focus-visible:outline-offset-3 focus-visible:outline-white active:scale-[0.98]";
const option =
  "min-h-16 rounded-xl bg-white px-5 py-3 text-left text-lg font-semibold outline-none focus-visible:outline-3 focus-visible:outline-offset-3 focus-visible:outline-marigold active:scale-[0.99]";

export function Practice() {
  const hydrated = useHydrated();
  const t = useText();
  const { lang, variantId, set } = useApp();
  const solved = useProgress((s) => s.solved);
  const { data, error, mutate } = useSWR<Bundle>(hydrated ? `/offline?lang=${lang}` : null, get, {
    revalidateOnFocus: false,
    keepPreviousData: true,
  });
  const engine = useMemo(() => data && new OfflineEngine(data), [data]);
  const [round, setRound] = useState<Round | null>(null);

  if (error && !data) {
    return (
      <main lang={lang} className="mx-auto w-full max-w-4xl flex-1 p-6">
        <ApiProblem onRetry={() => mutate()} />
      </main>
    );
  }
  if (!data?.catalog || !engine) {
    return (
      <main className="mx-auto w-full max-w-4xl flex-1 p-6">
        <Skeleton className="h-[70vh] w-full" />
      </main>
    );
  }

  const done = solved[variantId] ?? [];
  const total = engine.faultsFor(variantId).length;

  function nextCar() {
    const car = makeCar(engine!, variantId, new Set(done), Math.random);
    setRound({
      car,
      observations: car.observations,
      options: choices(engine!, car.observations, Math.random),
      verdicts: [],
      names: null,
      named: null,
    });
    window.scrollTo({ top: 0 });
  }

  function doCheck(check: string) {
    if (!round) return;
    const verdict = judgeChoice(engine!, round.observations, check);
    const answer = { check_id: check, result: answerOf(round.car.fault, check) };
    const observations = {
      ...round.observations,
      answers: [...round.observations.answers, answer],
    };
    setRound({
      ...round,
      observations,
      options: choices(engine!, observations, Math.random),
      verdicts: [...round.verdicts, verdict],
    });
    window.scrollTo({ top: 0 });
  }

  function name(fault: string) {
    if (!round) return;
    setRound({ ...round, named: fault });
    if (fault === round.car.fault.id && !done.includes(fault)) {
      useProgress.setState((s) => ({
        solved: { ...s.solved, [variantId]: [...(s.solved[variantId] ?? []), fault] },
      }));
    }
    window.scrollTo({ top: 0 });
  }

  return (
    <main lang={lang} className="mx-auto flex w-full max-w-4xl flex-1 flex-col sm:px-6 sm:py-6">
      {!round && (
        <div className="grid grid-cols-2 gap-3 px-5 pt-5 sm:px-0 sm:pt-0 sm:pb-5">
          <SelectField
            label={t("car")}
            value={variantId}
            options={data.catalog.variants.map((v) => ({ value: v.id, label: v.name }))}
            onChange={(id) => set({ variantId: id })}
          />
          <LanguageSelect />
        </div>
      )}
      <div className="flex min-h-[calc(100svh-3.5rem)] flex-col sm:min-h-[36rem] sm:overflow-hidden sm:rounded-xl sm:ring-1 sm:ring-border">
        {!round ? (
          <>
            <div className="flex-1 px-5 pt-7 pb-6 sm:px-8 sm:pt-10">
              <h1 className="type-wide text-3xl sm:text-5xl">{t("practiceTitle")}</h1>
              <p className="mt-4 max-w-prose text-xl text-muted-foreground">{t("practiceHelp")}</p>
              <p className="mt-6 text-lg font-semibold">
                {t("practiceCount", { n: done.length, all: total })}
              </p>
              <div className="mt-2 h-2 max-w-sm rounded-r bg-muted" aria-hidden>
                <div
                  className="h-full origin-left rounded-r bg-dado"
                  style={{ transform: `scaleX(${done.length / total})` }}
                />
              </div>
            </div>
            <div className="sticky bottom-0 grid bg-dado p-4 sm:p-8">
              <button type="button" onClick={nextCar} className={primary}>
                <CarFront className="size-6" aria-hidden />
                {t("practiceStart")}
              </button>
            </div>
          </>
        ) : round.named ? (
          <Result bundle={data} engine={engine} round={round} onNext={nextCar} />
        ) : (
          <>
            <div className="flex-1 px-5 pt-7 pb-6 sm:px-8 sm:pt-10">
              <Feedback bundle={data} round={round} />
              <h1 className="type-wide text-2xl sm:text-4xl">
                {t(round.names ? "practiceWhichFault" : "practiceWhich")}
              </h1>
              <h2 className="mt-5 text-sm text-muted-foreground">{t("reported")}</h2>
              <p className="mt-1 text-lg">
                {[
                  ...round.observations.symptoms.map((s) => data.symptoms[s]),
                  ...round.observations.dtcs.map((d) => data.dtcs[d]),
                ].join(", ")}
              </p>
              <Done bundle={data} answers={round.observations.answers.slice(0, -1)} />
            </div>
            <div className="grid gap-3 bg-dado p-4 sm:p-8">
              {round.names
                ? round.names.map((f) => (
                    <button key={f.id} type="button" className={option} onClick={() => name(f.id)}>
                      {f.name}
                    </button>
                  ))
                : round.options.map((c) => (
                    <button key={c} type="button" className={option} onClick={() => doCheck(c)}>
                      {data.checks[c].ask}
                      <span className="mt-0.5 block text-base font-normal text-muted-foreground">
                        {data.checks[c].minutes} {t("minutes")}
                      </span>
                    </button>
                  ))}
              {!round.names && round.verdicts.length > 0 && (
                <button
                  type="button"
                  className={primary}
                  onClick={() =>
                    setRound({
                      ...round,
                      names: faultChoices(engine, round.car, round.observations, Math.random),
                    })
                  }
                >
                  {t("practiceName")}
                </button>
              )}
            </div>
          </>
        )}
      </div>
    </main>
  );
}

/** What the last check showed, and if it was a useful one. */
function Feedback({ bundle, round }: { bundle: Bundle; round: Round }) {
  const t = useText();
  const verdict = round.verdicts.at(-1);
  const answer = round.observations.answers.at(-1);
  if (!verdict || !answer || round.names) return null;
  const Icon = verdict.good ? CircleCheck : Lightbulb;
  return (
    <div role="status" className="mb-7 rounded-lg bg-card p-5 ring-1 ring-border">
      <p className="text-lg">{bundle.checks[answer.check_id].ask}</p>
      <p className="type-wide mt-1 text-2xl">{t(answer.result === "yes" ? "yes" : "no")}</p>
      <p
        className={cn(
          "mt-3 flex items-start gap-2 border-t border-border pt-3 font-semibold",
          verdict.good ? "text-dado" : "text-[#7a4b00]",
        )}
      >
        <Icon className="mt-0.5 size-5 shrink-0" aria-hidden />
        <span>
          {t(verdict.good ? "practiceGood" : "practicePoor")}
          {!verdict.good && (
            <span className="block font-normal text-foreground">
              {bundle.checks[verdict.best].ask}
            </span>
          )}
        </span>
      </p>
    </div>
  );
}

function Done({ bundle, answers }: { bundle: Bundle; answers: Observations["answers"] }) {
  const t = useText();
  if (answers.length === 0) return null;
  return (
    <>
      <h2 className="mt-5 text-sm text-muted-foreground">{t("checksDone")}</h2>
      <ul className="mt-1 divide-y divide-border">
        {answers.map((a) => (
          <li key={a.check_id} className="flex justify-between gap-4 py-2">
            {bundle.checks[a.check_id].ask}
            <strong className="shrink-0">{t(a.result === "yes" ? "yes" : "no")}</strong>
          </li>
        ))}
      </ul>
    </>
  );
}

type ResultProps = { bundle: Bundle; engine: OfflineEngine; round: Round; onNext: () => void };

function Result({ bundle, engine, round, onNext }: ResultProps) {
  const t = useText();
  const { fault } = round.car;
  const right = round.named === fault.id;
  const cost = (checks: string[]) => ({
    n: checks.length,
    minutes: checks.reduce((sum, c) => sum + bundle.checks[c].minutes, 0),
  });
  const mine = cost(round.observations.answers.map((a) => a.check_id));
  const ustaad = cost(ustaadPath(engine, round.car));
  const proof = Object.keys(fault.checks).sort((a, b) => fault.checks[b] - fault.checks[a])[0];
  const repair = engine.repair(fault.id, [])!;
  return (
    <>
      <div className="flex-1 px-5 pt-7 pb-6 sm:px-8 sm:pt-10" role="status">
        <p className={cn("text-xl font-semibold", right ? "text-dado" : "text-destructive")}>
          {t(right ? "practiceRight" : "practiceWrong")}
        </p>
        <h1 className="type-wide mt-1 text-3xl sm:text-5xl">{fault.name}</h1>
        {right ? (
          <dl className="mt-6 grid max-w-md grid-cols-2 gap-6 border-y border-border py-4">
            {[
              [t("practiceYou"), mine] as const,
              ["Ustaad", ustaad] as const,
            ].map(([who, c]) => (
              <div key={who}>
                <dt className="text-muted-foreground">{who}</dt>
                <dd className="text-xl font-bold">{t("practiceCost", c)}</dd>
              </div>
            ))}
          </dl>
        ) : (
          <div className="mt-6 border-y border-border py-4">
            <p className="text-muted-foreground">{t("practiceProof")}</p>
            <p className="mt-1 text-lg font-semibold">{bundle.checks[proof].ask}</p>
          </div>
        )}
        {repair.locked ? (
          <>
            <p className="mt-6 text-lg font-semibold">{t("practiceHv")}</p>
            <ul className="mt-2 list-disc space-y-1 pl-5 text-lg">
              {repair.safety.map((s) => (
                <li key={s.id}>{s.text}</li>
              ))}
            </ul>
          </>
        ) : (
          <>
            <h2 className="mt-6 text-sm text-muted-foreground">{t("repair")}</h2>
            <ol className="mt-1 list-decimal space-y-1.5 pl-5 text-lg">
              {repair.steps.map((s) => (
                <li key={s.text_en}>{s.text}</li>
              ))}
            </ol>
          </>
        )}
      </div>
      <div className="sticky bottom-0 grid bg-dado p-4 sm:p-8">
        <button type="button" onClick={onNext} className={primary}>
          {t("practiceNext")}
          <ArrowRight className="size-5" aria-hidden />
        </button>
      </div>
    </>
  );
}
