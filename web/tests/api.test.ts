import { afterEach, beforeEach, expect, test, vi } from "vitest";

import {
  createTask,
  getHelpers,
  hearAnswer,
  hearReply,
  hearRequest,
  makePlans,
  playHelper,
  pressButton,
  readPhoto,
  readTask,
  type Problem,
} from "@/lib/api";

import { call, DETAILS, task } from "./fakes";

beforeEach(() => void vi.useFakeTimers());
afterEach(() => {
  vi.useRealTimers();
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

test("a request that got lost is sent once more, after a moment", async () => {
  const fetch = losing(1);
  const plans = makePlans("Kal Sunita");
  // Right away the phone would still be without a connection.
  await vi.advanceTimersByTimeAsync(990);
  expect(fetch).toHaveBeenCalledOnce();
  await vi.advanceTimersByTimeAsync(20);
  await expect(plans).resolves.toEqual({ jobs: [] });
  expect(fetch).toHaveBeenCalledTimes(2);
  expect(fetch.mock.calls[1]).toEqual(fetch.mock.calls[0]);
});

test("without internet we stop after the second try", async () => {
  const fetch = losing(9);
  const answer = expect(createTask("t1", DETAILS)).rejects.toThrow("Check your internet");
  await vi.runAllTimersAsync();
  await answer;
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
    const { fetch, limits, giveUp } = silent(halfway);
    const answer = send().catch((problem: Problem) => problem);
    giveUp();
    // No status: it may have worked, so the app looks before it says anything.
    expect(await answer).toMatchObject({ message: expect.stringContaining("too long"), status: undefined });
    expect(limits).toEqual([15_000]);
    expect(fetch).toHaveBeenCalledOnce();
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

const SPOKEN = new Blob(["haan, chalega"], { type: "audio/webm" });
const LISTENERS = [
  () => hearAnswer(task(), SPOKEN),
  () => hearReply(task(), call(), SPOKEN),
  () => hearRequest(SPOKEN),
];

/** Each request gets its own limit here, because the second one must not use up the first one's. */
function stuck(times: number) {
  vi.spyOn(AbortSignal, "timeout").mockImplementation((ms) => {
    const over = new AbortController();
    setTimeout(() => over.abort(), ms);
    return over.signal;
  });
  const fetch = vi.fn((_path: string, { signal }: RequestInit) =>
    times-- > 0
      ? new Promise<Response>((_, reject) => signal!.addEventListener("abort", () => reject(signal!.reason)))
      : Promise.resolve(Response.json({ text: "haan, chalega", yes: true, language: "Hindi" })),
  );
  vi.stubGlobal("fetch", fetch);
  return fetch;
}

test("a recording that gets stuck is sent once more", async () => {
  for (const listen of LISTENERS) {
    const fetch = stuck(1);
    const heard = listen();
    await vi.advanceTimersByTimeAsync(9900);
    expect(fetch).toHaveBeenCalledOnce();
    await vi.advanceTimersByTimeAsync(1200);
    expect(JSON.stringify(await heard)).toContain("haan, chalega");
    expect(fetch).toHaveBeenCalledTimes(2);
    expect(fetch.mock.calls[1][0]).toBe(fetch.mock.calls[0][0]);
    expect(fetch.mock.calls[1][1].body).toBe(SPOKEN);
    vi.restoreAllMocks();
  }
});

test("nobody waits longer than two tries for a recording", async () => {
  const fetch = stuck(9);
  const answer = hearRequest(SPOKEN).catch((problem: Problem) => problem);
  await vi.advanceTimersByTimeAsync(21_100);
  expect(await answer).toMatchObject({ message: expect.stringContaining("too long") });
  await vi.runAllTimersAsync();
  expect(fetch).toHaveBeenCalledTimes(2);
});

test("a recording that got lost is sent once more, but never after an answer", async () => {
  const lost = losing(1);
  const heard = hearRequest(SPOKEN);
  await vi.runAllTimersAsync();
  await heard;
  expect(lost).toHaveBeenCalledTimes(2);

  const fetch = vi.fn(async () => Response.json({ error: "I didn't hear anything." }, { status: 409 }));
  vi.stubGlobal("fetch", fetch);
  await expect(hearRequest(SPOKEN)).rejects.toThrow("I didn't hear anything.");
  expect(fetch).toHaveBeenCalledOnce();
});
