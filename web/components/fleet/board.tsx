"use client";

import useSWR from "swr";

import { ApiProblem } from "@/components/api-problem";
import { AddCar } from "@/components/fleet/add-car";
import { CarCard } from "@/components/fleet/car-card";
import { Confirm } from "@/components/fleet/confirm";
import { bay, PROBLEMS, statusIcon, statusText } from "@/components/fleet/status";
import { LanguageSelect } from "@/components/language-select";
import { Skeleton } from "@/components/ui/skeleton";
import { useHydrated } from "@/hooks/use-hydrated";
import { useText } from "@/hooks/use-text";
import { ApiError, type Fleet, type FleetStatus, get, post } from "@/lib/api";
import { useApp } from "@/lib/store";
import { cn } from "@/lib/utils";

const CHECK_EVERY_MS = 10_000;

/** The board with the time it was read, so that "2 hours ago" is counted from there. */
const read = async (path: string) => ({ ...(await get<Fleet>(path)), at: Date.now() });

export function FleetBoard({ id }: { id: string }) {
  const hydrated = useHydrated();
  const t = useText();
  const { lang, fleetId, set } = useApp();
  const path = `/fleets/${encodeURIComponent(id)}`;
  const { data, error, mutate } = useSWR(hydrated ? `${path}?lang=${lang}` : null, read, {
    refreshInterval: CHECK_EVERY_MS,
    keepPreviousData: true,
    shouldRetryOnError: false,
  });

  if (error instanceof ApiError && error.status === 404) {
    return (
      <main lang={lang} className="mx-auto w-full max-w-5xl flex-1 px-5 py-10">
        <h1 className="type-wide text-3xl">{t("fleetMissing")}</h1>
      </main>
    );
  }
  if (error && !data) {
    return (
      <main lang={lang} className="mx-auto w-full max-w-5xl flex-1 px-5 py-10">
        <ApiProblem onRetry={() => mutate()} />
      </main>
    );
  }
  if (!data) {
    return (
      <main className="mx-auto w-full max-w-5xl flex-1 space-y-4 px-5 py-10">
        <Skeleton className="h-12 w-2/3" />
        <Skeleton className="h-32 w-full" />
        <Skeleton className="h-64 w-full" />
      </main>
    );
  }

  const refresh = async () => void (await mutate());
  const counts = Object.keys(statusText)
    .map((s) => [s as FleetStatus, data.cars.filter((c) => c.status === s).length] as const)
    .filter(([, n]) => n > 0);
  const problems = data.cars.filter((c) => PROBLEMS.includes(c.status));
  const others = data.cars.filter((c) => !PROBLEMS.includes(c.status));

  return (
    <main lang={lang} className="mx-auto w-full max-w-5xl flex-1 px-5 py-8 sm:py-12">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <h1 className="type-wide min-w-0 text-3xl break-words sm:text-5xl">{data.name}</h1>
        <LanguageSelect className="w-40" />
      </div>
      {data.example && <p className="mt-2 text-lg">{t("fleetExampleNote")}</p>}
      {counts.length > 0 && (
        <p className="mt-3 flex flex-wrap gap-x-5 gap-y-1 text-lg" role="status">
          {counts.map(([s, n]) => (
            <span key={s}>
              {t(statusText[s])}: <strong>{n}</strong>
            </span>
          ))}
        </p>
      )}

      <ul className="mt-6 grid grid-cols-[repeat(auto-fill,minmax(6.5rem,1fr))] gap-2">
        {data.cars.map((c) => {
          const Icon = statusIcon[c.status];
          return (
            <li key={c.id}>
              <a
                href={`#${c.id}`}
                className={cn(
                  "flex h-24 flex-col justify-between rounded-t-lg border-b-4 border-foreground/25 p-3 outline-none focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-ring",
                  bay[c.status],
                )}
              >
                <Icon className="size-6" aria-hidden />
                <span className="truncate font-semibold">{c.label}</span>
                <span className="sr-only">{t(statusText[c.status])}</span>
              </a>
            </li>
          );
        })}
      </ul>
      <AddCar path={path} onAdded={refresh} />

      {problems.length > 0 && (
        <ul className="mt-8 space-y-4">
          {problems.map((c) => (
            <CarCard key={c.id} car={c} now={data.at} path={path} onChange={refresh} />
          ))}
        </ul>
      )}
      {others.length > 0 && (
        <ul className="mt-8 divide-y divide-border rounded-xl bg-card px-5 ring-1 ring-border">
          {others.map((c) => (
            <CarCard key={c.id} car={c} now={data.at} path={path} onChange={refresh} />
          ))}
        </ul>
      )}

      <div className="mt-10 max-w-prose space-y-2 text-muted-foreground">
        <p>{t("fleetPrivacy")}</p>
        {problems.length > 0 && (
          <p>
            {t("notDiagnosis")} {t("illustrative")}
          </p>
        )}
        <p>{t("fleetLink")}</p>
      </div>
      <Confirm
        className="mt-5"
        label={t("fleetDelete")}
        help={t("fleetDeleteHelp")}
        onConfirm={async () => {
          await post(`${path}/forget`, {});
          if (fleetId === id) set({ fleetId: null });
          await mutate();
        }}
      />
    </main>
  );
}
