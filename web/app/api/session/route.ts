/**
 * Workshop session. The token stays in a cookie that scripts in the page cannot read.
 */

import { cookies } from "next/headers";

import { API_URL, SESSION_COOKIE } from "@/lib/server";

const unreachable = () =>
  Response.json({ detail: "The Ustaad API is not reachable." }, { status: 502 });

export async function GET() {
  const token = (await cookies()).get(SESSION_COOKIE)?.value;
  if (!token) return Response.json({ workshop_id: null });
  try {
    const reply = await fetch(`${API_URL}/workshop/me`, {
      headers: { authorization: `Bearer ${token}` },
      cache: "no-store",
    });
    return Response.json(reply.ok ? await reply.json() : { workshop_id: null });
  } catch {
    return unreachable();
  }
}

export async function POST(request: Request) {
  let reply: Response;
  try {
    reply = await fetch(`${API_URL}/workshop/sign-in`, {
      method: "POST",
      headers: { "content-type": "application/json" },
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
  (await cookies()).set(SESSION_COOKIE, body.token, {
    httpOnly: true,
    sameSite: "strict",
    secure,
    path: "/api",
    maxAge: body.seconds,
  });
  return Response.json({ workshop_id: body.workshop_id });
}

export async function DELETE() {
  (await cookies()).delete({ name: SESSION_COOKIE, path: "/api" });
  return Response.json({ workshop_id: null });
}
