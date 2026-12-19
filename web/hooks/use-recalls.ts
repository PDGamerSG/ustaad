"use client";

import useSWR from "swr";

import { postKey, type Recall } from "@/lib/api";
import { useApp } from "@/lib/store";

const CHECK_EVERY_MS = 60_000;

type Car = { variantId: string; passportId?: string | null; fleetKey?: string | null };

/** Recalls that are not done on this car. Empty while there is no network. */
export function useRecalls({ variantId, passportId = null, fleetKey = null }: Car) {
  const lang = useApp((s) => s.lang);
  const { data, mutate } = useSWR<Recall[]>(
    [
      "/recalls/open",
      { variant_id: variantId, passport_id: passportId, fleet_key: fleetKey, lang },
    ],
    postKey,
    { refreshInterval: CHECK_EVERY_MS, shouldRetryOnError: false },
  );
  return { recalls: data ?? [], refresh: mutate };
}
