/** Server side only: where the API lives, and the cookies that hold the tokens. */

export const API_URL = process.env.API_URL ?? "http://localhost:8000";

/** The address of the browser, so that the API can limit one person and not everybody. */
export function clientHeaders(request: Request): Record<string, string> {
  const seen = request.headers.get("x-forwarded-for");
  return seen ? { "x-forwarded-for": seen } : {};
}

/** A workshop and the manufacturer can be signed in at the same time in one browser. */
export const accounts = {
  workshop: { cookie: "ustaad_workshop", signedOut: { workshop_id: null } },
  brand: { cookie: "ustaad_brand", signedOut: { brand: false } },
} as const;

export type Account = keyof typeof accounts;

/** Which account a call to the API belongs to. */
export function accountFor(path: string[]): Account {
  return path[0] === "brand" || path[0] === "insights" ? "brand" : "workshop";
}
