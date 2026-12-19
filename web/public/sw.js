/**
 * Keeps the app itself on the phone, so that it opens without a network.
 * Data is not cached here: lib/offline answers when the API cannot be reached.
 */

const SHELL = "ustaad-shell-v1";
const DATA = "ustaad-data-v1";
const FALLBACK_PAGE = "/workshop";
const MAX_FILES = 400;

self.addEventListener("install", () => self.skipWaiting());

self.addEventListener("activate", (event) => {
  event.waitUntil(
    (async () => {
      const names = await caches.keys();
      await Promise.all(
        names
          .filter((n) => n.startsWith("ustaad-") && n !== SHELL && n !== DATA)
          .map((n) => caches.delete(n)),
      );
      await self.clients.claim();
    })(),
  );
});

async function keep(request, response) {
  if (!response.ok || response.redirected) return;
  const cache = await caches.open(SHELL);
  await cache.put(request, response);
  const files = await cache.keys();
  await Promise.all(files.slice(0, Math.max(0, files.length - MAX_FILES)).map((f) => cache.delete(f)));
}

/** File names change with their content, so a kept file is always right. */
async function staticFile(event) {
  const kept = await caches.match(event.request);
  if (kept) return kept;
  const response = await fetch(event.request);
  event.waitUntil(keep(event.request, response.clone()));
  return response;
}

async function page(event) {
  const url = new URL(event.request.url);
  try {
    const response = await fetch(event.request);
    // Links to passports, bookings, skill records and fleets are secrets, so those pages are not kept.
    if (!/^\/(passport|booking|skills|fleet)\//.test(url.pathname)) {
      event.waitUntil(keep(url.pathname, response.clone()));
    }
    return response;
  } catch (error) {
    const kept = (await caches.match(url.pathname)) ?? (await caches.match(FALLBACK_PAGE));
    if (kept) return kept;
    throw error;
  }
}

self.addEventListener("fetch", (event) => {
  const { request } = event;
  const url = new URL(request.url);
  if (request.method !== "GET" || url.origin !== self.location.origin) return;
  if (url.pathname.startsWith("/_next/static/") || url.pathname === "/icon.svg") {
    event.respondWith(staticFile(event));
  } else if (request.mode === "navigate") {
    event.respondWith(page(event));
  }
});
