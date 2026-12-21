/**
 * Session of a workshop, or of the manufacturer with ?who=brand. The token stays in a cookie that scripts in the page cannot read.
 */

import { cookies } from "next/headers";

import { type Account, accounts, API_URL, clientHeaders } from "@/lib/server";

const unreachable = () =>
  Response.json({ detail: "The Ustaad API is not reachable." }, { status: 502 });

const accountOf = (request: Request): Account =>
  new URL(request.url).searchParams.get("who") === "brand" ? "brand" : "workshop";

export async function GET(request: Request) {
  const who = accountOf(request);
  const { cookie, signedOut } = accounts[who];
  const token = (await cookies()).get(cookie)?.value;
  if (!token) return Response.json(signedOut);
  try {
    const reply = await fetch(`${API_URL}/${who}/me`, {
      headers: { authorization: `Bearer ${token}` },
      cache: "no-store",
    });
    return Response.json(reply.ok ? await reply.json() : signedOut);
  } catch {
    return unreachable();
  }
}

export async function POST(request: Request) {
  const who = accountOf(request);
  let reply: Response;
  try {
    reply = await fetch(`${API_URL}/${who}/sign-in`, {
      method: "POST",
      headers: { "content-type": "application/json", ...clientHeaders(request) },
      body: await request.text(),
      cache: "no-store",
    });
  } catch {
    return unreachable();
  }
  const body = await reply.json();
  if (!reply.ok) return Response.json(body, { status: reply.status });

  const protocol = request.headers.get("x-forwarded-proto") ?? new URL(request.url).protocol;
  const secure = protocol.startsWith("https");
  (await cookies()).set(accounts[who].cookie, body.token, {
    httpOnly: true,
    sameSite: "strict",
    secure,
    path: "/api",
    maxAge: body.seconds,
  });
  return Response.json(who === "brand" ? { brand: true } : { workshop_id: body.workshop_id });
}

export async function DELETE(request: Request) {
  const { cookie, signedOut } = accounts[accountOf(request)];
  (await cookies()).delete({ name: cookie, path: "/api" });
  return Response.json(signedOut);
}
