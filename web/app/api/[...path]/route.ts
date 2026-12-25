/**
 * Passes every /api request on to the backend. BACKEND_URL is read on each request, so it can
 * be set when the app starts and not only when it is built.
 */

// Longer than the backend ever needs, so we never report a failure while it is still working.
const TIMEOUT_MS = 150_000;
// Nothing the app sends comes close to this.
const MAX_BYTES = 10_000;

const refuse = (status: number, error: string) => Response.json({ error }, { status });

/** Reads the request, but stops as soon as it is too long. */
async function readShort(request: Request): Promise<string | null> {
  if (Number(request.headers.get("Content-Length")) > MAX_BYTES) return null;
  const reader = request.body?.getReader();
  const decoder = new TextDecoder();
  let text = "";
  let bytes = 0;
  while (reader) {
    const { done, value } = await reader.read();
    if (done) break;
    bytes += value.byteLength;
    if (bytes > MAX_BYTES) {
      void reader.cancel();
      return null;
    }
    text += decoder.decode(value, { stream: true });
  }
  return text + decoder.decode();
}

/**
 * The visitor's address, for the limits. Every host puts it somewhere else, and anything a
 * visitor sends can be made up, so we only trust the place we were told about.
 */
function visitorAddress(request: Request): string | undefined {
  // Vercel sets this one itself and throws away what the visitor sent.
  const name = process.env.VISITOR_HEADER || (process.env.VERCEL && "x-vercel-forwarded-for");
  if (!name) return undefined;
  const fromEnd = Number(process.env.VISITOR_FROM_END || 1);
  // With a typo here we would read an address the visitor made up. Trust none instead.
  if (!Number.isInteger(fromEnd) || fromEnd < 1) return undefined;
  return request.headers.get(name)?.split(",").at(-fromEnd)?.trim();
}

async function forward(request: Request): Promise<Response> {
  const headers = new Headers();
  let body: string | null | undefined;

  if (request.method !== "GET") {
    // Another website must not be able to spend our credits through a visitor's browser.
    const from = request.headers.get("Sec-Fetch-Site");
    if (from && from !== "same-origin") return refuse(403, "Please use GharSet itself.");
    body = await readShort(request);
    if (body === null) return refuse(413, "Too long.");
    // Pass on what they really sent. The backend only accepts JSON.
    headers.set("Content-Type", request.headers.get("Content-Type") ?? "text/plain");
  }

  // Without it, the backend counts everyone as one visitor. Strict, but nobody can cheat.
  const visitor = visitorAddress(request);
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
