// @vitest-environment node
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { GET, POST } from "@/app/api/[...path]/route";
import { scriptRules } from "@/proxy";
import vercel from "../../vercel.json";

const backend = vi.fn();
const JSON_TYPE = { "Content-Type": "application/json" };

const post = (headers: Record<string, string>, body = "{}") =>
  POST(new Request("http://gharset.test/api/plans?x=1", { method: "POST", headers, body }));

beforeEach(() => {
  backend.mockReset().mockResolvedValue(Response.json({ ok: true }));
  vi.stubGlobal("fetch", backend);
});
afterEach(() => {
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
});

test.each(["http://backend:8000", "http://backend:8000/", "http://backend:8000//"])(
  "BACKEND_URL works as %s",
  async (url) => {
    vi.stubEnv("BACKEND_URL", url);
    expect((await post(JSON_TYPE)).status).toBe(200);
    expect(backend.mock.calls[0][0]).toBe("http://backend:8000/api/plans?x=1");
  },
);

test.each(["cross-site", "same-site"])("a %s request can't spend credits", async (site) => {
  const response = await post({ ...JSON_TYPE, "Sec-Fetch-Site": site });
  expect(response.status).toBe(403);
  expect(backend).not.toHaveBeenCalled();
});

test("the backend sees the real content type, so it can refuse a plain form", async () => {
  await post({ "Content-Type": "text/plain", "Sec-Fetch-Site": "same-origin" });
  expect(backend.mock.calls[0][1].headers.get("Content-Type")).toBe("text/plain");
});

const MADE_UP = "1.1.1.1";
const VISITOR = "203.0.113.7";
const PROXY = "10.0.0.1";

test.each([
  ["nothing is set", undefined, undefined, `${MADE_UP}, ${VISITOR}`, null],
  ["the host adds the visitor last", "x-forwarded-for", undefined, `${MADE_UP}, ${VISITOR}`, VISITOR],
  ["the host adds itself last", "x-forwarded-for", "2", `${MADE_UP}, ${VISITOR}, ${PROXY}`, VISITOR],
  ["the header is shorter than expected", "x-forwarded-for", "2", VISITOR, null],
  ["the host uses another header", "x-real-ip", undefined, MADE_UP, null],
  ["the position is 0", "x-forwarded-for", "0", `${MADE_UP}, ${VISITOR}`, null],
  ["the position is negative", "x-forwarded-for", "-1", `${MADE_UP}, ${VISITOR}`, null],
  ["the position is not whole", "x-forwarded-for", "0.5", `${MADE_UP}, ${VISITOR}`, null],
  ["the position is a typo", "x-forwarded-for", "last", `${MADE_UP}, ${VISITOR}`, null],
])("the visitor's address when %s", async (_, header, fromEnd, forwarded, expected) => {
  if (header) vi.stubEnv("VISITOR_HEADER", header);
  if (fromEnd) vi.stubEnv("VISITOR_FROM_END", fromEnd);
  await post({ ...JSON_TYPE, "X-Forwarded-For": forwarded, "X-Visitor": MADE_UP });
  expect(backend.mock.calls[0][1].headers.get("X-Visitor")).toBe(expected);
});

test("on Vercel, everyone gets their own limit without extra settings", async () => {
  const sent = { ...JSON_TYPE, "X-Forwarded-For": VISITOR, "X-Visitor": MADE_UP };
  vi.stubEnv("VERCEL", "1");
  await post(sent);
  expect(backend.mock.calls[0][1].headers.get("X-Visitor")).toBe(VISITOR);

  // Anywhere else a visitor could send this header themselves.
  vi.stubEnv("VERCEL", undefined);
  await post(sent);
  expect(backend.mock.calls[1][1].headers.get("X-Visitor")).toBeNull();
});

test.each([
  ["image/jpeg", "photo", 1_500_000, 200],
  ["image/jpeg", "photo", 1_500_001, 413],
  // Only there, and only a photo.
  ["image/jpeg", "plans", 10_001, 413],
  ["image/jpeg", "tasks/photo", 10_001, 413],
  ["image/png", "photo", 10_001, 413],
  ["audio/webm", "photo", 10_001, 413],
  ["image/jpeg", "listen", 10_001, 413],
])("%s to /%s with %i bytes: %i", async (kind, path, size, status) => {
  const url = `http://gharset.test/api/${path}`;
  const body = new Uint8Array(size);
  const init = { method: "POST", headers: { "Content-Type": kind }, body };
  expect((await POST(new Request(url, init))).status).toBe(status);
  expect(backend).toHaveBeenCalledTimes(status === 200 ? 1 : 0);
});

test("on Vercel, only the web app has a public address", () => {
  const everything = { source: "/(.*)", destination: { service: "web" } };
  expect(vercel.rewrites).toEqual([everything]);
  expect(vercel.services.web.bindings).toEqual([
    { type: "service", service: "backend", format: "url", env: "BACKEND_URL" },
  ]);
});

test("something very long never reaches the backend", async () => {
  expect((await post(JSON_TYPE, "a".repeat(10_001))).status).toBe(413);
  expect(backend).not.toHaveBeenCalled();
});

test("a recording may be bigger, but only where we listen", async () => {
  const send = (path: string, bytes: number) =>
    POST(
      new Request(`http://gharset.test/api${path}`, {
        method: "POST",
        headers: { "Content-Type": "audio/webm" },
        body: new Uint8Array(bytes).fill(200),
      }),
    );
  expect((await send("/listen", 200_000)).status).toBe(200);
  expect(new Uint8Array(backend.mock.calls[0][1].body)).toEqual(new Uint8Array(200_000).fill(200));
  expect(backend.mock.calls[0][1].headers.get("Content-Type")).toBe("audio/webm");
  expect((await send("/tasks/t1/calls/c1/listen", 200_000)).status).toBe(200);
  expect((await send("/listen", 1_000_001)).status).toBe(413);
  expect((await send("/plans", 10_001)).status).toBe(413);
  expect((await send("/plan?x=/listen", 10_001)).status).toBe(413);
  expect(backend).toHaveBeenCalledTimes(2);
});

test("an endless upload is refused after the first few bytes", async () => {
  let sent = 0;
  const body = new ReadableStream({
    pull(stream) {
      sent += 4_000;
      stream.enqueue(new Uint8Array(4_000));
    },
  });
  const init = { method: "POST", headers: JSON_TYPE, body, duplex: "half" };
  const response = await POST(new Request("http://gharset.test/api/plans", init));
  expect(response.status).toBe(413);
  expect(sent).toBeLessThan(30_000);
  expect(backend).not.toHaveBeenCalled();
});

test("Indian scripts arrive in one piece", async () => {
  const text = JSON.stringify({ text: "नाही हो, मला गावी जायचं आहे. ".repeat(12) });
  const bytes = new TextEncoder().encode(text);
  const body = new ReadableStream({
    start(stream) {
      // Cut in the middle of a letter.
      stream.enqueue(bytes.slice(0, 12));
      stream.enqueue(bytes.slice(12));
      stream.close();
    },
  });
  const init = { method: "POST", headers: JSON_TYPE, body, duplex: "half" };
  await POST(new Request("http://gharset.test/api/plans", init));
  expect(new TextDecoder().decode(backend.mock.calls[0][1].body)).toBe(text);
});

test("a backend that is down gives a plain message", async () => {
  backend.mockRejectedValue(new Error("connect ECONNREFUSED 10.0.0.5"));
  const response = await GET(new Request("http://gharset.test/api/helpers"));
  expect(response.status).toBe(502);
  expect(await response.text()).not.toContain("10.0.0.5");
});

test("only scripts with this visit's code may run", () => {
  const rules = scriptRules("abc", false);
  expect(rules).toContain("script-src 'self' 'nonce-abc' 'strict-dynamic';");
  expect(rules).not.toContain("unsafe-eval");
  expect(rules).toContain("frame-ancestors 'none'");
});
