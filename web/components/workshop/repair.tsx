"use client";

import { LockKeyhole, ShieldAlert, Volume2 } from "lucide-react";
import { useState } from "react";
import useSWR from "swr";

import { ApiProblem } from "@/components/api-problem";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Skeleton } from "@/components/ui/skeleton";
import { Odometer } from "@/components/workshop/odometer";
import { PersonField } from "@/components/workshop/person";
import { useCloseJob } from "@/components/workshop/use-close-job";
import { useText } from "@/hooks/use-text";
import { useSpeak } from "@/hooks/use-voice";
import { type Candidate, money, postKey, type Repair as RepairData } from "@/lib/api";
import { useApp } from "@/lib/store";
import { cn } from "@/lib/utils";

export function Repair({ candidate }: { candidate: Candidate }) {
  const { lang, variantId, safety } = useApp();
  const { data, error, mutate } = useSWR<RepairData>(
    ["/repair", { variant_id: variantId, fault_id: candidate.fault_id, lang, confirmed: safety }],
    postKey,
    { revalidateOnFocus: false, keepPreviousData: true },
  );

  if (error && !data) {
    return (
      <div className="flex-1 px-5 sm:px-8">
        <ApiProblem onRetry={() => mutate()} />
      </div>
    );
  }
  if (!data) {
    return (
      <div className="flex-1 space-y-4 px-5 py-8 sm:px-8">
        <Skeleton className="h-10 w-2/3" />
        <Skeleton className="h-56 w-full" />
      </div>
    );
  }
  return data.locked ? (
    <SafetyGate items={data.safety} offline={data.needs_network} />
  ) : (
    <Steps key={candidate.fault_id} candidate={candidate} repair={data} />
  );
}

function SafetyGate({ items, offline }: { items: RepairData["safety"]; offline?: boolean }) {
  const t = useText();
  const set = useApp((s) => s.set);
  const [done, setDone] = useState<string[]>([]);
  return (
    <>
      <div className="flex-1 px-5 pt-7 pb-6 sm:px-8 sm:pt-10">
        <h1 className="type-wide flex gap-3 text-2xl text-destructive sm:text-3xl">
          <ShieldAlert className="mt-0.5 size-8 shrink-0" aria-hidden />
          {t("safetyTitle")}
        </h1>
        <ul className="mt-6 divide-y divide-border">
          {items.map((item) => (
            <li key={item.id}>
              <label className="flex min-h-16 cursor-pointer items-center gap-4 py-3 text-lg">
                <Checkbox
                  className="size-7 bg-card [&_svg]:size-5"
                  checked={done.includes(item.id)}
                  onCheckedChange={(on) =>
                    setDone((d) => (on ? [...d, item.id] : d.filter((x) => x !== item.id)))
                  }
                />
                <span>
                  {item.text}
                  {item.text !== item.text_en && (
                    <span lang="en" className="block text-base text-muted-foreground">
                      {item.text_en}
                    </span>
                  )}
                </span>
              </label>
            </li>
          ))}
        </ul>
      </div>
      <div className="sticky bottom-0 z-10 grid bg-dado p-4 sm:p-8">
        {offline && (
          <p role="alert" className="mb-3 text-lg font-semibold text-white">
            {t("safetyOffline")}
          </p>
        )}
        <Button
          disabled={offline || done.length < items.length}
          onClick={() => set({ safety: done })}
          className="min-h-16 rounded-xl bg-marigold text-lg font-semibold text-foreground hover:bg-marigold/90"
        >
          <LockKeyhole className="size-5" aria-hidden />
          {t("unlock")}
        </Button>
      </div>
    </>
  );
}

function Steps({ candidate, repair }: { candidate: Candidate; repair: RepairData }) {
  const t = useText();
  const { speak } = useSpeak();
  const { close, busy } = useCloseJob();
  const [done, setDone] = useState<number[]>([]);
  return (
    <>
      <div className="flex-1 px-5 pt-7 pb-6 sm:px-8 sm:pt-10">
        <p className="text-muted-foreground">
          {t("repair")} ({repair.minutes} {t("minutes")})
        </p>
        <h1 className="type-wide mt-1 text-2xl sm:text-3xl">{candidate.name}</h1>

        <ol className="mt-6">
          {repair.steps.map((step, i) => (
            <li key={step.text_en} className="flex gap-3 border-t border-border py-3">
              <label className="flex flex-1 cursor-pointer gap-4">
                <Checkbox
                  className="mt-0.5 size-7 bg-card [&_svg]:size-5"
                  checked={done.includes(i)}
                  onCheckedChange={(on) =>
                    setDone((d) => (on ? [...d, i] : d.filter((x) => x !== i)))
                  }
                />
                <span className={cn("text-lg", done.includes(i) && "text-muted-foreground")}>
                  {i + 1}. {step.text}
                  {step.text !== step.text_en && (
                    <span lang="en" className="block text-base text-muted-foreground">
                      {step.text_en}
                    </span>
                  )}
                </span>
              </label>
              <Button
                variant="ghost"
                size="icon"
                className="size-11"
                aria-label={`${t("readAloud")}: ${i + 1}`}
                onClick={() => speak(step.text)}
              >
                <Volume2 className="size-5" aria-hidden />
              </Button>
            </li>
          ))}
        </ol>

        <section className="mt-6">
          <h2 className="text-sm text-muted-foreground">{t("tools")}</h2>
          <p className="mt-1">{repair.tools.join(", ")}</p>
        </section>

        {repair.parts.length > 0 && (
          <section className="mt-6">
            <h2 className="text-sm text-muted-foreground">{t("parts")}</h2>
            <ul className="mt-1 divide-y divide-border">
              {repair.parts.map((p) => (
                <li key={p.id} className="flex flex-wrap items-baseline justify-between gap-x-6 py-2.5">
                  <span>{p.name}</span>
                  <span className="tabular-nums">
                    {t("newPart")} {money(p.price)}
                    {p.reman_price !== null && (
                      <span className="ml-4 font-semibold text-dado">
                        {t("remanPart")} {money(p.reman_price)}
                      </span>
                    )}
                  </span>
                </li>
              ))}
            </ul>
            <p className="mt-1 text-sm text-muted-foreground">{t("illustrative")}</p>
          </section>
        )}
      </div>

      <div className="grid gap-3 bg-dado p-5 sm:p-8">
        <PersonField />
        <Odometer />
        <p className="text-lg font-semibold text-white">{t("closeQuestion")}</p>
        <div className="grid gap-3 sm:grid-cols-2">
          <Button
            disabled={busy}
            onClick={() => close("fixed", candidate.fault_id)}
            className="min-h-16 rounded-xl bg-marigold text-lg font-semibold text-foreground hover:bg-marigold/90"
          >
            {t("fixed")}
          </Button>
          <Button
            variant="secondary"
            disabled={busy}
            onClick={() => close("not_fixed", candidate.fault_id)}
            className="min-h-16 rounded-xl bg-white text-lg font-semibold hover:bg-white/90"
          >
            {t("notFixed")}
          </Button>
        </div>
      </div>
    </>
  );
}
