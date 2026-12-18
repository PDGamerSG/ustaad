/** Server side only: where the API lives, and the cookie that holds the workshop token. */

export const API_URL = process.env.API_URL ?? "http://localhost:8000";
export const SESSION_COOKIE = "ustaad_workshop";
