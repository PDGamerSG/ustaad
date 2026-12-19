"use client";

import { useCallback } from "react";

import { type Key, translate } from "@/lib/i18n";
import { useApp } from "@/lib/store";

/** Screen text in the chosen language. */
export function useText() {
  const lang = useApp((s) => s.lang);
  return useCallback(
    (key: Key, values?: Record<string, string | number>) => translate(lang, key, values),
    [lang],
  );
}
