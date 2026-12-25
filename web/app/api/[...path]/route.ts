/**
 * Passes every /api request on to the backend. BACKEND_URL is read on each request, so it can
 * be set when the app starts and not only when it is built.
 */

// Longer than the backend ever needs, so we never report a failure while it is still working.
const TIMEOUT_MS = 150_000;
// Nothing the app sends comes close to this.
const MAX_LENGTH = 10_000;

const refuse = (status: number, error: string) => Response.json({ error }, { status });

async function forward(request: Request): Promise<Response> {
  const headers = new Headers();
  let body: string | undefined;

  if (request.method !== "GET") {
    // Another website must not be able to spend our credits through a visitor's browser.
    const from = request.headers.get("Sec-Fetch-Site");
    if (from && from !== "same-origin") return refuse(403, "Please use GharSet itself.");
    if (Number(request.headers.get("Content-Length")) > MAX_LENGTH) return refuse(413, "Too long.");
    body = await request.text();
    if (body.length > MAX_LENGTH) return refuse(413, "Too long.");
    // Pass on what they really sent. The backend only accepts JSON.
    headers.set("Content-Type", request.headers.get("Content-Type") ?? "text/plain");
  }

  // The host adds the visitor's address at the end. Anything before it could be made up.
  const visitor = request.headers.get("X-Forwarded-For")?.split(",").at(-1)?.trim();
  if (visitor) headers.set("X-Visitor", visitor);

  const backend = (process.env.BACKEND_URL || "http://127.0.0.1:8000").replace(/\/+$/, "");
  const { pathname, search } = new URL(request.url);
  try {
    const response = await fetch(backend + pathname + search, {
      method: request.method,
      headers,
      body,
      cache: "no-store",
      signal: AbortSignal.timeout(TIMEOUT_MS),
    });
    return new Response(response.body, {
      status: response.status,
      headers: {
        "Content-Type": response.headers.get("Content-Type") ?? "application/json",
        "Cache-Control": "no-store",
      },
    });
  } catch {
    return refuse(502, "GharSet isn't answering right now. Please try again.");
  }
}

export { forward as GET, forward as POST };
