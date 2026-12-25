import { act, cleanup, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { useFlow } from "@/lib/useFlow";

import {
  call,
  calling,
  declined,
  DETAILS,
  fakeBackend,
  later,
  PLAN,
  problem,
  stopped,
  SUNITA,
  task,
  verdict,
} from "./fakes";

const TASK = "/tasks/t1";
const REPLY = `${TASK}/calls/c1/simulate`;

async function start(routes: Record<string, unknown>) {
  const backend = fakeBackend({ "/helpers": [SUNITA], "/tasks": task(), ...routes });
  vi.stubGlobal("fetch", backend.fetch);
  const { result } = renderHook(() => useFlow());
  await act(() => vi.advanceTimersByTimeAsync(0));
  return { backend, flow: () => result.current };
}

/** Let everything that is due happen. */
const pass = (ms = 0) => act(() => vi.advanceTimersByTimeAsync(ms));

beforeEach(() => vi.useFakeTimers());
afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

test("helpers are loaded again if the backend was not up when the page opened", async () => {
  const { backend, flow } = await start({ "/helpers": problem(502, "down"), "/plan": PLAN });
  expect(flow().helpers).toEqual([]);
  backend.routes["/helpers"] = [SUNITA];
  await act(() => flow().ask("Sunita ko bulao"));
  expect(flow().helpers).toEqual([SUNITA]);
  expect(flow().plan).toEqual(PLAN);
});

test("if the helpers still can't be loaded, we say so and don't show an empty list", async () => {
  const { flow } = await start({ "/helpers": problem(502, "Not answering"), "/plan": PLAN });
  await act(() => flow().ask("Sunita ko bulao"));
  expect(flow().error).toBe("Not answering");
  expect(flow().plan).toBeNull();
});

test("start over before the task exists: no call is ever placed", async () => {
  const creating = later();
  const { backend, flow } = await start({
    "/tasks": creating.wait,
    [`${TASK}/actions stop`]: stopped(),
  });
  act(() => void flow().approve(DETAILS));
  act(() => flow().startAgain());
  creating.finish(task());
  await pass();
  expect(backend.sent).not.toContain(`${TASK}/actions call`);
  expect(backend.sent).toContain(`${TASK}/actions stop`);
  expect(flow().task).toBeNull();
  expect(flow().busy).toBe(false);
});

test("start over while the call is being placed: the call is stopped", async () => {
  const placing = later();
  const { backend, flow } = await start({
    [`${TASK}/actions call`]: placing.wait,
    [`${TASK}/actions stop`]: stopped(),
  });
  act(() => void flow().approve(DETAILS));
  await pass();
  act(() => flow().startAgain());
  placing.finish(calling());
  await pass();
  expect(backend.sent.at(-1)).toBe(`${TASK}/actions stop`);
  expect(flow().task).toBeNull();
});

test("start over while a reply is judged: the old result never comes back", async () => {
  const judging = later();
  const { backend, flow } = await start({
    [`${TASK}/actions call`]: calling(),
    [`${TASK}/actions stop`]: stopped(),
    [REPLY]: judging.wait,
  });
  await act(() => flow().approve(DETAILS));
  act(() => void flow().answer({ reply: "Nahi" }));
  act(() => flow().startAgain());
  judging.finish(declined());
  await pass(5000);
  expect(backend.sent).toContain(`${TASK}/actions stop`);
  expect(flow().task).toBeNull();
  expect(flow().error).toBe("");
});

test("if leaving doesn't stop the call, we say so", async () => {
  const { flow } = await start({
    [`${TASK}/actions call`]: calling(),
    [`${TASK}/actions stop`]: problem(502, "down"),
    [TASK]: problem(502, "down"),
  });
  await act(() => flow().approve(DETAILS));
  act(() => flow().startAgain());
  await pass();
  expect(flow().error).toContain("couldn't stop the call to Sunita");
});

test("stop works while a reply is being judged", async () => {
  const judging = later();
  const { flow } = await start({
    [`${TASK}/actions call`]: calling(),
    [`${TASK}/actions stop`]: stopped(),
    [REPLY]: judging.wait,
  });
  await act(() => flow().approve(DETAILS));
  act(() => void flow().answer({ reply: "Haan, 6 baje" }));
  await act(() => flow().stop());
  expect(flow().task?.status).toBe("cancelled");
  judging.finish({ ...stopped(), version: 10 });
  await pass();
  expect(flow().task?.version).toBe(10);
  expect(flow().busy).toBe(false);
});

test("a slow answer is waited for, not reported as a failure", async () => {
  const { backend, flow } = await start({
    [`${TASK}/actions call`]: calling(),
    [REPLY]: problem(502, "Too slow"),
    [TASK]: calling({ reply: "Nahi" }), // Still judging the first reply.
  });
  await act(() => flow().approve(DETAILS));
  act(() => void flow().answer({ reply: "Nahi" }));
  await pass(4000);
  expect([flow().moment, flow().error]).toEqual(["thinking", ""]);
  backend.routes[TASK] = declined();
  await pass(2000);
  expect(flow().task?.status).toBe("awaiting_backup_approval");
  expect([flow().error, flow().busy]).toEqual(["", false]);
});

test("if judging failed, the call is open again for another try", async () => {
  const { flow } = await start({
    [`${TASK}/actions call`]: calling(),
    [REPLY]: problem(503, "The Sarvam credits have run out."),
    [TASK]: calling(),
  });
  await act(() => flow().approve(DETAILS));
  await pass(3000);
  await act(() => flow().answer({ reply: "Nahi" }));
  expect([flow().moment, flow().busy]).toEqual(["talking", false]);
  expect(flow().error).toBe("The Sarvam credits have run out.");
});

test("an older version never replaces a newer one", async () => {
  const pressing = later();
  const { flow } = await start({
    [`${TASK}/actions call`]: declined(),
    [`${TASK}/actions call_backup`]: pressing.wait,
    [`${TASK}/actions stop`]: stopped(),
  });
  await act(() => flow().approve(DETAILS));
  act(() => void flow().press("call_backup"));
  await act(() => flow().stop());
  pressing.finish(task({ version: 4, calls: [call({ verdict: verdict("declined") })] }));
  await pass();
  expect(flow().task?.version).toBe(9);
});
