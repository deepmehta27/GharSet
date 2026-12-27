import { afterEach, expect, test, vi } from "vitest";

import {
  createTask,
  getHelpers,
  makePlans,
  playHelper,
  pressButton,
  readPhoto,
  readTask,
  type Problem,
} from "@/lib/api";

import { call, DETAILS, task } from "./fakes";

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

/** A connection that is lost `times` times before it works. */
function losing(times: number) {
  const fetch = vi.fn(async (_path: string, _init: RequestInit) => {
    if (times-- > 0) throw new TypeError("Load failed");
    return Response.json({ jobs: [] });
  });
  vi.stubGlobal("fetch", fetch);
  return fetch;
}

test("a request that got lost is sent once more", async () => {
  const fetch = losing(1);
  await expect(makePlans("Kal Sunita")).resolves.toEqual({ jobs: [] });
  expect(fetch).toHaveBeenCalledTimes(2);
  expect(fetch.mock.calls[1]).toEqual(fetch.mock.calls[0]);
});

test("without internet we stop after the second try", async () => {
  const fetch = losing(9);
  await expect(createTask("t1", DETAILS)).rejects.toThrow("Check your internet");
  expect(fetch).toHaveBeenCalledTimes(2);
});

test("an answer from the backend is never asked for again", async () => {
  const fetch = vi.fn(async () => Response.json({ error: "Too fast." }, { status: 429 }));
  vi.stubGlobal("fetch", fetch);
  await expect(makePlans("Kal Sunita")).rejects.toThrow("Too fast.");
  expect(fetch).toHaveBeenCalledOnce();
});

test("a photo is only sent once, because every page costs money", async () => {
  const fetch = losing(9);
  await expect(readPhoto(new Blob(["photo"]))).rejects.toThrow("Check your internet");
  expect(fetch).toHaveBeenCalledOnce();
});

test("a button and a reply are only sent once, because they change the call", async () => {
  for (const send of [() => pressButton(task(), "call"), () => playHelper(task(), call(), {})]) {
    const fetch = losing(9);
    await expect(send()).rejects.toThrow("Check your internet");
    expect(fetch).toHaveBeenCalledOnce();
  }
});

/** A server that never answers, or that starts an answer and then goes quiet. */
function silent(halfway = false) {
  const over = new AbortController();
  const limits: number[] = [];
  vi.spyOn(AbortSignal, "timeout").mockImplementation((ms) => {
    limits.push(ms);
    return over.signal;
  });
  const fetch = vi.fn((_path: string, { signal }: RequestInit) => {
    const never = new Promise<never>((_, reject) => {
      if (signal?.aborted) reject(signal.reason);
      signal?.addEventListener("abort", () => reject(signal.reason));
    });
    return halfway ? Promise.resolve({ ok: true, status: 200, json: () => never }) : never;
  });
  vi.stubGlobal("fetch", fetch);
  return { fetch, limits, giveUp: () => over.abort() };
}

test.each([false, true])("a button never waits for an answer that isn't coming", async (halfway) => {
  const quick = [getHelpers, () => createTask("t1", DETAILS), () => readTask("t1"), () => pressButton(task(), "call")];
  for (const send of quick) {
    const { limits, giveUp } = silent(halfway);
    const answer = send().catch((problem: Problem) => problem);
    giveUp();
    // No status: it may have worked, so the app looks before it says anything.
    expect(await answer).toMatchObject({ message: expect.stringContaining("too long"), status: undefined });
    expect(limits).toEqual([15_000]);
    vi.restoreAllMocks();
  }
});

test("a plan and a reply may take longer, because a model has to think", async () => {
  const { limits, fetch } = silent();
  void makePlans("Kal Sunita");
  void playHelper(task(), call(), {});
  expect([fetch.mock.calls.length, limits]).toEqual([2, []]);
});

test("a photo gets more time than a button, but not forever", async () => {
  const { limits, giveUp } = silent();
  const answer = readPhoto(new Blob(["photo"])).catch((problem: Problem) => problem);
  giveUp();
  expect(await answer).toMatchObject({ message: expect.stringContaining("too long") });
  expect(limits).toEqual([30_000]);
});
