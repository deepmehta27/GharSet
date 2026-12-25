/**
 * Passes every /api request on to the backend. BACKEND_URL is read on each request, so it can
 * be set when the app starts and not only when it is built.
 */

// Longer than the backend ever needs, so we never report a failure while it is still working.
const TIMEOUT_MS = 150_000;

async function forward(request: Request): Promise<Response> {
  const backend = process.env.BACKEND_URL || "http://127.0.0.1:8000";
  const { pathname, search } = new URL(request.url);
  try {
    const response = await fetch(backend + pathname + search, {
      method: request.method,
      headers: { "Content-Type": "application/json" },
      body: request.method === "GET" ? undefined : await request.text(),
      cache: "no-store",
      signal: AbortSignal.timeout(TIMEOUT_MS),
    });
    return new Response(response.body, {
      status: response.status,
      headers: { "Content-Type": response.headers.get("Content-Type") ?? "application/json" },
    });
  } catch {
    return Response.json(
      { error: "GharSet isn't answering right now. Please try again." },
      { status: 502 },
    );
  }
}

export { forward as GET, forward as POST };
