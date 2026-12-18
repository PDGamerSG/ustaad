"use client";

import useSWR from "swr";

import { type Catalog, type Health, get } from "@/lib/api";

const once = { revalidateOnFocus: false };

export const useHealth = () => useSWR<Health>("/health", get, once);

export const useCatalog = (lang: string) =>
  useSWR<Catalog>(`/catalog?lang=${lang}`, get, { ...once, keepPreviousData: true });
