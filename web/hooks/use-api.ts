"use client";

import useSWR from "swr";

import { type BrandSession, type Catalog, type Health, get, type Session } from "@/lib/api";

const once = { revalidateOnFocus: false };

export const useHealth = () => useSWR<Health>("/health", get, once);

export const useCatalog = (lang: string) =>
  useSWR<Catalog>(`/catalog?lang=${lang}`, get, { ...once, keepPreviousData: true });

export const useSession = () => useSWR<Session>("/session", get, once);

export const useBrandSession = () => useSWR<BrandSession>("/session?who=brand", get, once);
