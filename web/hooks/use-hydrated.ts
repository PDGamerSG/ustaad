"use client";

import { useSyncExternalStore } from "react";

const never = () => () => {};

/** False on the server and on the first paint, so saved state cannot break hydration. */
export function useHydrated() {
  return useSyncExternalStore(
    never,
    () => true,
    () => false,
  );
}
