// @vitest-environment node
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { GET, POST } from "@/app/api/[...path]/route";
import { scriptRules } from "@/proxy";

const backend = vi.fn();
const JSON_TYPE = { "Content-Type": "application/json" };

const post = (headers: Record<string, string>, body = "{}") =>
  POST(new Request("http://gharset.test/api/plan?x=1", { method: "POST", headers, body }));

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
    expect(backend.mock.calls[0][0]).toBe("http://backend:8000/api/plan?x=1");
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

test("a visitor can't make up their own address", async () => {
  await post({ ...JSON_TYPE, "X-Forwarded-For": "1.1.1.1, 203.0.113.7", "X-Visitor": "1.1.1.1" });
  expect(backend.mock.calls[0][1].headers.get("X-Visitor")).toBe("203.0.113.7");
  await post({ ...JSON_TYPE, "X-Visitor": "1.1.1.1" });
  expect(backend.mock.calls[1][1].headers.get("X-Visitor")).toBeNull();
});

test("something very long never reaches the backend", async () => {
  expect((await post(JSON_TYPE, "a".repeat(10_001))).status).toBe(413);
  expect(backend).not.toHaveBeenCalled();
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
