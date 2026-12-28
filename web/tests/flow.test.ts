import { act, cleanup, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { OFFLINE } from "@/lib/api";
import { useHouse } from "@/lib/useHouse";

import {
  call,
  calling,
  declined,
  DETAILS,
  fakeBackend,
  later,
  offline,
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
  const { result } = renderHook(() => useHouse());
  await act(() => vi.advanceTimersByTimeAsync(0));
  return { backend, flow: () => result.current };
}

/** Let everything that is due happen. */
const pass = (ms = 0) => act(() => vi.advanceTimersByTimeAsync(ms));
/** After this we don't try a lost request again. */
const tried = () => pass(1000);

beforeEach(() => vi.useFakeTimers());
afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

test("helpers are loaded again if the backend was not up when the page opened", async () => {
  const { backend, flow } = await start({ "/helpers": problem(502, "down"), "/plans": { jobs: [PLAN], notes: [] } });
  expect(flow().helpers).toEqual([]);
  backend.routes["/helpers"] = [SUNITA];
  await act(() => flow().ask("Sunita ko bulao"));
  expect(flow().helpers).toEqual([SUNITA]);
  expect(flow().plan).toEqual(PLAN);
});

test("helpers show up by themselves once the server is awake", async () => {
  const { backend, flow } = await start({ "/helpers": problem(502, "down") });
  await pass(3000);
  expect([flow().helpers, flow().error]).toEqual([[], ""]);
  backend.routes["/helpers"] = [SUNITA];
  await pass(3000);
  expect(flow().helpers).toEqual([SUNITA]);
  // Nobody asks again after that.
  const asked = backend.sent.length;
  await pass(60_000);
  expect(backend.sent).toHaveLength(asked);
});

test("we don't ask a server forever that stays down", async () => {
  const { backend } = await start({ "/helpers": problem(502, "down") });
  await pass(300_000);
  expect(backend.sent.filter((name) => name === "/helpers")).toHaveLength(10);
});

test("after leaving the page nobody asks for the helpers", async () => {
  const { backend } = await start({ "/helpers": problem(502, "down") });
  cleanup();
  await pass(60_000);
  expect(backend.sent).toHaveLength(1);
});

test("if the helpers still can't be loaded, we say so and don't show an empty list", async () => {
  const { flow } = await start({ "/helpers": problem(502, "Not answering"), "/plans": { jobs: [PLAN], notes: [] } });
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
  expect(flow().note).toContain("couldn't stop the call to Sunita");
  act(() => flow().closeNote());
  expect(flow().note).toBe("");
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

test("a lost answer while approving never places a second call", async () => {
  // Both requests worked, but we only hear "no internet".
  const { backend, flow } = await start({ [`${TASK}/actions call`]: offline, [TASK]: offline });
  await act(() => flow().approve(DETAILS));
  await tried();
  expect([flow().task, flow().error]).toEqual([null, expect.stringContaining("can't reach")]);

  backend.routes["/tasks"] = calling(); // The backend knows this plan and gives the same task.
  await act(() => flow().approve(DETAILS));
  expect(flow().task?.status).toBe("calling");
  expect(new Set(backend.ids).size).toBe(1);
  expect(backend.ids).toHaveLength(2);
  expect(backend.sent.filter((name) => name.endsWith("actions call"))).toHaveLength(1);
});

test("tapping again while we wait for the connection never places a second call", async () => {
  const { backend, flow } = await start({ [`${TASK}/actions call`]: offline, [TASK]: offline });
  await act(() => flow().approve(DETAILS));
  await pass(500);
  expect([flow().busy, flow().error]).toEqual([true, ""]);
  await act(() => flow().approve(DETAILS));
  backend.routes[TASK] = calling();
  await pass(500);
  expect([flow().task?.status, flow().busy, flow().error]).toEqual(["calling", false, ""]);
  expect(backend.sent.filter((name) => name.endsWith("actions call"))).toHaveLength(1);
});

test("if only the answer got lost, we look once and carry on", async () => {
  const { backend, flow } = await start({
    [`${TASK}/actions call`]: problem(502, "Not answering"),
    [TASK]: calling(),
  });
  await act(() => flow().approve(DETAILS));
  expect([flow().task?.status, flow().error]).toEqual(["calling", ""]);
});

test("changing the plan after a lost answer stops the first call before a new one", async () => {
  const { backend, flow } = await start({ [`${TASK}/actions call`]: offline, [TASK]: offline });
  await act(() => flow().approve(DETAILS));
  await tried();

  // Still offline: we can't be sure, so nobody is called.
  await act(() => flow().approve({ ...DETAILS, arrive_at: "19:00" }));
  await tried();
  expect(backend.ids).toHaveLength(1);

  Object.assign(backend.routes, {
    [TASK]: calling(),
    [`${TASK}/actions stop`]: stopped(),
    [`${TASK}/actions call`]: calling(),
  });
  backend.sent.length = 0;
  await act(() => flow().approve({ ...DETAILS, arrive_at: "19:00" }));
  expect(backend.sent).toEqual([
    TASK,
    `${TASK}/actions stop`,
    "/tasks",
    `${TASK}/actions call`,
  ]);
  expect(new Set(backend.ids).size).toBe(2);
});

test("leaving after a lost answer stops the call", async () => {
  const { backend, flow } = await start({ [`${TASK}/actions call`]: offline, [TASK]: offline });
  await act(() => flow().approve(DETAILS));
  await tried();
  Object.assign(backend.routes, { [TASK]: calling(), [`${TASK}/actions stop`]: stopped() });
  act(() => flow().startAgain());
  await pass();
  expect(backend.sent.at(-1)).toBe(`${TASK}/actions stop`);
  expect(flow().note).toBe("");
});

test("stopping the call clears an old error", async () => {
  const { flow } = await start({
    [`${TASK}/actions call`]: calling(),
    [`${TASK}/actions stop`]: stopped(),
    [REPLY]: problem(503, "Please try again."),
    [TASK]: calling(),
  });
  await act(() => flow().approve(DETAILS));
  await act(() => flow().answer({ reply: "Nahi" }));
  expect(flow().error).toBe("Please try again.");
  await act(() => flow().stop());
  expect([flow().task?.status, flow().error]).toEqual(["cancelled", ""]);
});

test("a reply that fails after the call was stopped shows no error", async () => {
  const judging = later();
  const { backend, flow } = await start({
    [`${TASK}/actions call`]: calling(),
    [`${TASK}/actions stop`]: stopped(),
    [REPLY]: judging.wait,
  });
  await act(() => flow().approve(DETAILS));
  act(() => void flow().answer({ reply: "Nahi" }));
  await act(() => flow().stop());
  backend.routes[TASK] = offline;
  judging.finish(problem(503, "Please try again.")());
  await pass();
  expect([flow().task?.status, flow().error]).toEqual(["cancelled", ""]);
});

test("leaving a task that no longer exists is not a problem", async () => {
  const { flow } = await start({
    [`${TASK}/actions call`]: calling(),
    [`${TASK}/actions stop`]: problem(404, "Not found"),
    [TASK]: problem(404, "Not found"),
  });
  await act(() => flow().approve(DETAILS));
  act(() => flow().startAgain());
  await pass();
  expect([flow().note, flow().error]).toEqual(["", ""]);
});

test("a yes that comes in after leaving is not lost", async () => {
  const { backend, flow } = await start({
    [`${TASK}/actions call`]: calling(),
    [`${TASK}/actions stop`]: stopped(),
    [REPLY]: problem(502, "Too slow"),
    [TASK]: calling({ reply: "Haan, 6 baje" }),
  });
  await act(() => flow().approve(DETAILS));
  act(() => void flow().answer({ reply: "Haan, 6 baje" }));
  act(() => flow().startAgain());
  await pass();
  const yes = call({ reply: "Haan, 6 baje", ended_at: "now", verdict: verdict("confirmed") });
  backend.routes[TASK] = { ...stopped(), calls: [yes] };
  await pass(2000);
  expect(flow().note).toContain("Sunita had already said yes");
  expect(flow().task).toBeNull();
});

test("calls work over plain http, where browsers have no randomUUID", async () => {
  vi.stubGlobal("crypto", { getRandomValues: crypto.getRandomValues.bind(crypto) });
  const { backend, flow } = await start({ [`${TASK}/actions call`]: calling() });
  await act(() => flow().approve(DETAILS));
  expect(flow().task?.status).toBe("calling");
  expect(backend.ids[0]).toMatch(/^[0-9a-f]{32}$/);
});

test("a server that stopped while judging lets you try again", async () => {
  const { backend, flow } = await start({
    [`${TASK}/actions call`]: calling(),
    [REPLY]: problem(502, "Not answering"),
    [TASK]: calling({ reply: "Nahi" }),
  });
  await act(() => flow().approve(DETAILS));
  await pass(3000);
  act(() => void flow().answer({ reply: "Nahi" }));
  await pass(20_000);
  expect(flow().moment).toBe("thinking");
  backend.routes[TASK] = calling(); // The backend noticed, and gave the reply back.
  await pass(2000);
  expect([flow().moment, flow().busy, flow().error]).toEqual(["talking", false, "Not answering"]);
});

test("we wait longer than the backend ever judges, but not forever", async () => {
  const { flow } = await start({
    [`${TASK}/actions call`]: calling(),
    [REPLY]: problem(502, "Too slow"),
    [TASK]: calling({ reply: "Nahi" }),
  });
  await act(() => flow().approve(DETAILS));
  await pass(3000);
  act(() => void flow().answer({ reply: "Nahi" }));
  await pass(65_000);
  expect(flow().moment).toBe("thinking");
  await pass(25_000);
  expect([flow().moment, flow().busy]).toEqual(["talking", false]);
});

/** `declined`, but nobody has translated their words yet. */
const untranslated = () => {
  const next = declined();
  return { ...next, calls: [{ ...next.calls[0], meaning_due: true }] };
};
const translated = () => {
  const next = declined();
  const meaning = { reply_en: "No", translated: true, reply_hi: "नहीं", translated_hi: true };
  return { ...next, calls: [{ ...next.calls[0], ...meaning, meaning_due: false }] };
};
const MEANING = `${TASK}/calls/c1/meaning`;

test("the verdict is there first, and what they said in our language after it", async () => {
  const slow = later();
  const { backend, flow } = await start({
    [`${TASK}/actions call`]: calling(),
    [REPLY]: untranslated(),
    [MEANING]: slow.wait,
  });
  await act(() => flow().approve(DETAILS));
  await pass(3000);
  await act(() => flow().answer({ reply: "Nahi" }));
  expect(flow().task).toMatchObject({ status: "awaiting_backup_approval", calls: [{ reply_en: null }] });
  expect(flow().busy).toBe(false); // They can already tap.
  await act(async () => slow.finish(translated()));
  await pass();
  expect(flow().task).toEqual(translated());
  expect(backend.sent.filter((path) => path === MEANING)).toHaveLength(1);
});

test("a translation never takes them back to where they were", async () => {
  const slow = later();
  const second = { ...calling(), version: 4 };
  second.calls = [...untranslated().calls, call({ id: "c2" })];
  const { flow } = await start({
    [`${TASK}/actions call`]: calling(),
    [REPLY]: untranslated(),
    [MEANING]: slow.wait,
    [`${TASK}/actions call_backup`]: second,
  });
  await act(() => flow().approve(DETAILS));
  await pass(3000);
  await act(() => flow().answer({ reply: "Nahi" }));
  await act(() => flow().press("call_backup"));
  await act(async () => slow.finish(translated()));
  await pass();
  expect(flow().task).toMatchObject({ version: 4, status: "calling" });
  expect(flow().task?.calls).toMatchObject([{ reply_en: "No" }, { id: "c2", reply_en: null }]);
});

test("without a translation there is no error, and we don't ask again", async () => {
  const { backend, flow } = await start({
    [`${TASK}/actions call`]: calling(),
    [REPLY]: untranslated(),
    [MEANING]: problem(502, "Not answering"),
  });
  await act(() => flow().approve(DETAILS));
  await pass(3000);
  await act(() => flow().answer({ reply: "Nahi" }));
  await pass(5000);
  expect(flow().error).toBe("");
  expect(flow().task?.calls[0]).toMatchObject({ reply_en: null, meaning_due: false });
  expect(backend.sent.filter((path) => path === MEANING)).toHaveLength(1);
});

test("a translation that comes after they left doesn't bring the task back", async () => {
  const slow = later();
  const { flow } = await start({
    [`${TASK}/actions call`]: calling(),
    [REPLY]: untranslated(),
    [MEANING]: slow.wait,
    [`${TASK}/actions stop`]: stopped(),
  });
  await act(() => flow().approve(DETAILS));
  await pass(3000);
  await act(() => flow().answer({ reply: "Nahi" }));
  await act(() => flow().startAgain());
  await act(async () => slow.finish(translated()));
  await pass(1000);
  expect(flow().task).toBeNull();
});

/** Lost on the way the first time, then this. */
const lostOnce = (then: unknown) => {
  let tries = 0;
  return () => (tries++ ? (typeof then === "function" ? then() : then) : offline());
};
const BACKUP = `${TASK}/actions call_backup`;
const rekhaCalled = () => ({ ...calling(), version: 4 });

test("a tap that got lost on the way is sent once more, and nobody sees an error", async () => {
  const { backend, flow } = await start({
    [`${TASK}/actions call`]: declined(),
    [BACKUP]: lostOnce(rekhaCalled()),
  });
  await act(() => flow().approve(DETAILS));
  act(() => void flow().press("call_backup"));
  await pass(500);
  expect([flow().busy, flow().error]).toEqual([true, ""]);
  await pass(600);
  expect([flow().task?.version, flow().busy, flow().error]).toEqual([4, false, ""]);
  expect(backend.sent.filter((name) => name === BACKUP)).toHaveLength(2);
});

test("if the first tap did arrive, the second changes nothing and we show what happened", async () => {
  const { backend, flow } = await start({
    [`${TASK}/actions call`]: declined(),
    // The backend placed the call, but the answer got lost. The second tap is too late.
    [BACKUP]: lostOnce(problem(409, "This changed in the meantime.")),
    [TASK]: rekhaCalled(),
  });
  await act(() => flow().approve(DETAILS));
  act(() => void flow().press("call_backup"));
  await pass(1100);
  expect([flow().task?.version, flow().error]).toEqual([4, ""]);
  expect(backend.sent.filter((name) => name === BACKUP)).toHaveLength(2);
});

test("if the connection stays lost, we say so after the second try", async () => {
  const { backend, flow } = await start({
    [`${TASK}/actions call`]: declined(),
    [BACKUP]: offline,
    [TASK]: declined(),
  });
  await act(() => flow().approve(DETAILS));
  act(() => void flow().press("call_backup"));
  await pass(1100);
  expect([flow().task?.version, flow().busy, flow().error]).toEqual([3, false, OFFLINE]);
  expect(backend.sent.filter((name) => name === BACKUP)).toHaveLength(2);
});

test("only a tap that never got an answer is sent again", async () => {
  const { backend, flow } = await start({
    [`${TASK}/actions call`]: declined(),
    [BACKUP]: problem(503, "The Sarvam credits have run out."),
    [TASK]: declined(),
  });
  await act(() => flow().approve(DETAILS));
  await act(() => flow().press("call_backup"));
  await pass(2000);
  expect(flow().error).toBe("The Sarvam credits have run out.");
  expect(backend.sent.filter((name) => name === BACKUP)).toHaveLength(1);
});

test("after start over, a lost tap is not sent again", async () => {
  const { backend, flow } = await start({
    [`${TASK}/actions call`]: declined(),
    [BACKUP]: lostOnce(rekhaCalled()),
    [TASK]: declined(),
    [`${TASK}/actions stop`]: stopped(),
  });
  await act(() => flow().approve(DETAILS));
  act(() => void flow().press("call_backup"));
  await pass(500);
  await act(() => flow().startAgain());
  await pass(2000);
  expect(flow().task).toBeNull();
  expect(backend.sent.filter((name) => name === BACKUP)).toHaveLength(1);
});
