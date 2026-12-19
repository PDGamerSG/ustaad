"use client";

import useSWR from "swr";

import { ApiProblem } from "@/components/api-problem";
import { Skeleton } from "@/components/ui/skeleton";
import { useHydrated } from "@/hooks/use-hydrated";
import { useText } from "@/hooks/use-text";
import { ApiError, type Booking, type BookingStatus, get } from "@/lib/api";
import type { Key } from "@/lib/i18n";
import { useApp } from "@/lib/store";
import { cn } from "@/lib/utils";

const CHECK_EVERY_MS = 10_000;

export const bookingLine: Record<BookingStatus, Key> = {
  waiting: "bookWaiting",
  part_ready: "bookReady",
  part_ordered: "bookOrdered",
  arrived: "bookArrived",
};

export function BookingStatusPage({ id }: { id: string }) {
  const hydrated = useHydrated();
  const t = useText();
  const lang = useApp((s) => s.lang);
  const { data, error, mutate } = useSWR<Booking>(
    hydrated ? `/bookings/${encodeURIComponent(id)}` : null,
    get,
    {
      refreshInterval: (b) => (b?.status === "arrived" ? 0 : CHECK_EVERY_MS),
      shouldRetryOnError: false,
    },
  );

  if (error && !data) {
    const missing = error instanceof ApiError && error.status === 404;
    return (
      <main lang={lang} className="mx-auto w-full max-w-2xl flex-1 px-5 py-10">
        {missing ? (
          <h1 className="type-wide text-3xl">{t("bookMissing")}</h1>
        ) : (
          <ApiProblem onRetry={() => mutate()} />
        )}
      </main>
    );
  }
  if (!data) {
    return (
      <main className="mx-auto w-full max-w-2xl flex-1 px-5 py-10">
        <Skeleton className="h-72 w-full" />
      </main>
    );
  }
  return (
    <main lang={lang} className="mx-auto w-full max-w-2xl flex-1 px-5 py-8 sm:py-12">
      <h1 className="type-wide text-3xl sm:text-5xl">{data.workshop}</h1>
      <p className="mt-2 text-lg text-muted-foreground">{data.car}</p>

      <div className="mt-7 overflow-hidden rounded-xl ring-1 ring-border">
        <div className="bg-card p-6">
          <p className="text-muted-foreground">{t("bookCode")}</p>
          <p className="type-wide mt-1 text-6xl tracking-widest" translate="no">
            {data.code}
          </p>
        </div>
        <p
          role="status"
          className={cn(
            "p-6 text-xl font-semibold",
            data.status === "part_ready" || data.status === "arrived"
              ? "bg-dado text-white"
              : "bg-marigold",
          )}
        >
          {t(bookingLine[data.status])}
        </p>
      </div>
      <p className="mt-5 text-muted-foreground">{t("bookPrivacy")}</p>
    </main>
  );
}
