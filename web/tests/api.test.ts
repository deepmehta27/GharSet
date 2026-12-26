import { afterEach, expect, test, vi } from "vitest";

import { createTask, makePlans, playHelper, pressButton } from "@/lib/api";

import { call, DETAILS, task } from "./fakes";

afterEach(() => vi.unstubAllGlobals());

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

test("a button and a reply are only sent once, because they change the call", async () => {
  for (const send of [() => pressButton(task(), "call"), () => playHelper(task(), call(), {})]) {
    const fetch = losing(9);
    await expect(send()).rejects.toThrow("Check your internet");
    expect(fetch).toHaveBeenCalledOnce();
  }
});
