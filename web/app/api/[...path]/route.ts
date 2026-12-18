/** Passes browser calls to the Ustaad API, so the API address stays on the server. */

const API_URL = process.env.API_URL ?? "http://localhost:8000";

async function forward(request: Request, context: { params: Promise<{ path: string[] }> }) {
  const { path } = await context.params;
  const target = new URL(path.map(encodeURIComponent).join("/"), `${API_URL}/`);
  target.search = new URL(request.url).search;

  const headers = new Headers();
  const type = request.headers.get("content-type");
  if (type) headers.set("content-type", type);

  try {
    const response = await fetch(target, {
      method: request.method,
      headers,
      body: request.method === "GET" ? undefined : await request.arrayBuffer(),
      cache: "no-store",
      signal: AbortSignal.timeout(60_000),
    });
    return new Response(response.body, {
      status: response.status,
      headers: { "content-type": response.headers.get("content-type") ?? "application/json" },
    });
  } catch {
    return Response.json({ detail: "The Ustaad API is not reachable." }, { status: 502 });
  }
}

export { forward as GET, forward as POST };
