/** Answers API calls from this phone when the network is gone. */

import { create } from "zustand";

import type { Health } from "@/lib/api";
import { type Bundle, FORMAT, type Observations, OfflineEngine } from "@/lib/offline/engine";

const DATA = "ustaad-data-v1";
const SHELL = "ustaad-shell-v1";
const REFRESH_AFTER_MS = 60 * 60 * 1000;

type Network = { offline: boolean; madeAt: string | null; appKept: boolean };

/**
 * `madeAt` is the date of the data on this phone, or null if there is none yet.
 * `appKept` is true once the app itself can open without a network.
 */
export const useNetwork = create<Network>(() => ({
  offline: false,
  madeAt: null,
  appKept: false,
}));

const engines = new Map<string, { bundle: Bundle; engine: OfflineEngine }>();
const address = (lang: string) => `/api/offline?lang=${lang}`;
const supported = () => typeof caches !== "undefined";

async function load(lang: string) {
  const ready = engines.get(lang);
  if (ready) return ready;
  if (!supported()) return null;
  const kept = await caches.match(address(lang), { cacheName: DATA });
  if (!kept) return null;
  const bundle: Bundle = await kept.json();
  if (bundle.format !== FORMAT) return null; // kept by an older version of the app
  const loaded = { bundle, engine: new OfflineEngine(bundle) };
  engines.set(lang, loaded);
  return loaded;
}

/** Fetches the data for one language, at most once an hour. */
export async function prepare(lang: string): Promise<void> {
  if (!supported()) return;
  const have = (await load(lang))?.bundle.made_at;
  if (have) useNetwork.setState({ madeAt: have });
  if (have && Date.now() - Date.parse(have) < REFRESH_AFTER_MS) return;
  const response = await fetch(address(lang));
  if (!response.ok) return;
  const copy = response.clone();
  const bundle: Bundle = await response.json();
  await (await caches.open(DATA)).put(address(lang), copy);
  engines.set(lang, { bundle, engine: new OfflineEngine(bundle) });
  useNetwork.setState({ madeAt: bundle.made_at ?? null });
}

/** Keeps the app itself: this page and every file it has loaded so far. */
export async function keepApp(): Promise<void> {
  if (!supported() || !("serviceWorker" in navigator)) return;
  await navigator.serviceWorker.register("/sw.js");
  const files = performance
    .getEntriesByType("resource")
    .map((r) => new URL(r.name))
    .filter((u) => u.origin === location.origin && u.pathname.startsWith("/_next/static/"))
    .map((u) => u.pathname);
  const shell = await caches.open(SHELL);
  await Promise.all(["/workshop", "/practice", "/icon.svg", ...new Set(files)].map((f) => shell.add(f)));
  await navigator.serviceWorker.ready;
  useNetwork.setState({ appKept: true });
}

/** The answer to a failed API call, or undefined if this phone cannot give one. */
export async function answerOffline(path: string, body?: unknown): Promise<unknown> {
  const url = new URL(path, "http://offline");
  const request = (body ?? {}) as Record<string, unknown>;
  const asked = url.searchParams.get("lang") ?? (request.lang as string | undefined);

  if (url.pathname === "/session") return { workshop_id: null, brand: false };
  if (url.pathname === "/health") {
    return {
      store: "phone",
      language_models: [],
      can_translate: false,
      can_listen: false,
      can_speak: false,
      demo_sign_in: false,
    } satisfies Health;
  }
  const loaded = await load(asked ?? lastLanguage());
  if (!loaded) return undefined;
  switch (url.pathname) {
    case "/offline":
      return loaded.bundle;
    case "/catalog":
      return loaded.bundle.catalog;
    case "/understand":
      return loaded.engine.understand(request.text as string, request.variant_id as string);
    case "/diagnose":
      return loaded.engine.diagnose(request as unknown as Observations);
    case "/repair":
      return (
        loaded.engine.repair(request.fault_id as string, request.confirmed as string[]) ?? undefined
      );
    default:
      return undefined;
  }
}

/** Understanding words does not depend on the language, so any loaded one will do. */
function lastLanguage(): string {
  return [...engines.keys()].at(-1) ?? "en";
}
