import { act, cleanup, fireEvent, render, renderHook, screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { App } from "@/components/App";
import { useHouse } from "@/lib/useHouse";

import { ASHA, call, calling, DETAILS, fakeBackend, later, offline, problem, realCall, task, verdict } from "./fakes";

vi.mock("@/components/Stage", () => ({ Stage: () => null }));

const ASK = "/tasks/t1/calls/c1/result";
const HERS = { ...DETAILS, helper_id: ASHA.id };
const waiting = () => task({ simulated: false, helper: ASHA });
const sorted = () => ({
  ...realCall(),
  ...{ version: 3, status: "confirmed" as const, options: [], headline: "Sorted." },
  calls: [call({ helper: ASHA, simulated: false, ended_at: "x", reply: "Haan, 6 baje", verdict: verdict("confirmed") })],
});
const pass = (ms = 0) => act(() => vi.advanceTimersByTimeAsync(ms));

async function start(routes: Record<string, unknown>) {
  const backend = fakeBackend({
    "/helpers": [ASHA],
    "/tasks": waiting(),
    "/tasks/t1/actions call": realCall(),
    [ASK]: realCall(),
    ...routes,
  });
  vi.stubGlobal("fetch", backend.fetch);
  const { result } = renderHook(() => useHouse());
  await pass();
  await act(() => result.current.approve(HERS) as unknown as Promise<void>);
  await pass();
  const asked = () => backend.sent.filter((name) => name === ASK).length;
  return { backend, asked, flow: () => result.current };
}

beforeEach(() => {
  localStorage.clear();
  vi.useFakeTimers();
});
afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

const HERS_REPLY = "Haan, 6 baje";
const YES = "Asha had already said yes. Please tell them if you don't need them.";
const STOPPED = "Stopped, but I can't hang up a real call. Please tell Asha yourself.";
const cancelled = (changes = {}) => ({
  ...realCall(changes),
  ...{ version: 9, status: "cancelled" as const, options: [], headline: STOPPED },
});
/** They said yes after the user had stopped. */
const tooLate = () => ({ ...sorted(), version: 10, status: "cancelled" as const, headline: "Stopped, but Asha said yes." });
const KEY = "gharset.realcall";

/** The page is loaded again while the backend still has this task. */
async function reload(routes: Record<string, unknown>) {
  localStorage.setItem(KEY, "t1");
  const backend = fakeBackend({ "/helpers": [ASHA], ...routes });
  vi.stubGlobal("fetch", backend.fetch);
  const { result } = renderHook(() => useHouse());
  await pass();
  return { backend, asked: () => backend.sent.filter((name) => name === ASK).length, flow: () => result.current };
}

test("a real call has no pretend ringing or voice, and we ask until it is over", async () => {
  const { backend, asked, flow } = await start({});
  await pass(2500);
  expect([flow().task?.status, flow().yourTurn, asked()]).toEqual(["calling", false, 2]);
  expect(backend.sent.some((name) => name.includes("voice") || name.includes("simulate"))).toBe(false);

  backend.routes[ASK] = sorted();
  await pass(500);
  expect([flow().task?.status, asked()]).toEqual(["confirmed", 3]);
  await pass(60_000);
  expect(asked()).toBe(3);
});

test("we show their words while they are judged", async () => {
  const { backend, flow } = await start({ [ASK]: realCall({ reply: HERS_REPLY }) });
  await pass(1000);
  expect([flow().task?.calls[0].reply, flow().moment, flow().task?.status]).toEqual([HERS_REPLY, "thinking", "calling"]);
  backend.routes[ASK] = sorted();
  await pass(1000);
  expect(flow().task?.status).toBe("confirmed");
});

test("we never ask twice at the same time", async () => {
  const slow = later<unknown>();
  const { asked, flow } = await start({ [ASK]: slow.wait });
  await pass(10_000);
  expect(asked()).toBe(1);
  slow.finish(sorted());
  await pass();
  expect(flow().task?.status).toBe("confirmed");
});

test("a lost answer is nothing to worry about, and a real problem is shown until it is over", async () => {
  const { backend, flow } = await start({ [ASK]: offline });
  await pass(5000);
  expect([flow().error, flow().task?.status]).toEqual(["", "calling"]);
  backend.routes[ASK] = problem(503, "I can't reach my notes right now. Please try again in a moment.");
  await pass(5000);
  expect(flow().error).toContain("I can't reach my notes");
  backend.routes[ASK] = realCall();
  await pass(5000);
  expect([flow().error, flow().task?.status]).toEqual(["", "calling"]);
});

test.each([404, 409])("after a %i there is nothing left to ask", async (status) => {
  const { asked, flow } = await start({ [ASK]: problem(status, "I can't ask from here.") });
  await pass(10_000);
  expect([asked(), flow().error, localStorage.getItem(KEY)]).toEqual([1, "I can't ask from here.", null]);
});

test("whoever stops waiting still hears that they said yes", async () => {
  const { backend, flow } = await start({ [ASK]: cancelled(), "/tasks/t1/actions stop": cancelled() });
  await act(() => flow().stop());
  await pass(5000);
  expect(flow().task?.headline).toBe(STOPPED);
  backend.routes[ASK] = tooLate();
  await pass(1000);
  expect([flow().task?.headline, flow().note]).toEqual(["Stopped, but Asha said yes.", ""]);
});

test("whoever leaves hears that the phone still rings, and later that they said yes", async () => {
  const { backend, asked, flow } = await start({ [ASK]: cancelled(), "/tasks/t1/actions stop": cancelled() });
  act(() => flow().startAgain());
  await pass();
  expect([flow().task, flow().note]).toEqual([null, STOPPED]);
  await pass(5000);
  expect([flow().task, flow().note, asked()]).toEqual([null, STOPPED, 5]);
  backend.routes[ASK] = tooLate();
  await pass(1000);
  // Only a note. The old task doesn't come back.
  expect([flow().task, flow().note]).toEqual([null, YES]);
  const before = asked();
  await pass(10_000);
  expect([asked(), localStorage.getItem(KEY)]).toEqual([before, null]);
});

test("a phone that starts to ring after they left is not forgotten either", async () => {
  const ringing = later<unknown>();
  const backend = fakeBackend({
    ...{ "/helpers": [ASHA], "/tasks": waiting(), "/tasks/t1/actions call": ringing.wait },
    ...{ "/tasks/t1/actions stop": cancelled(), [ASK]: tooLate() },
  });
  vi.stubGlobal("fetch", backend.fetch);
  const { result } = renderHook(() => useHouse());
  await pass();
  act(() => void result.current.approve(HERS));
  await pass();
  act(() => result.current.startAgain());
  ringing.finish(realCall());
  await pass();
  expect(result.current.note).toBe(STOPPED);
  await pass(1000);
  expect([result.current.task, result.current.note]).toEqual([null, YES]);
});

test("after a reload the call is still there", async () => {
  await start({});
  expect(localStorage.getItem(KEY)).toBe("t1");
  cleanup();

  const { backend, flow } = await reload({ "/tasks/t1": realCall(), [ASK]: realCall() });
  expect([flow().task?.status, flow().callId]).toEqual(["calling", "c1"]);
  backend.routes[ASK] = sorted();
  await pass(1000);
  expect([flow().task?.status, localStorage.getItem(KEY)]).toEqual(["confirmed", null]);
});

test("if the call ended before the page was back, we show how it went", async () => {
  const { asked, flow } = await reload({ "/tasks/t1": sorted() });
  await pass(5000);
  expect([flow().task?.status, asked(), localStorage.getItem(KEY)]).toEqual(["confirmed", 0, null]);
});

test("a call they had stopped doesn't come back, but a yes to it does", async () => {
  const { flow } = await reload({ "/tasks/t1": cancelled(), [ASK]: tooLate() });
  expect([flow().task, flow().note]).toEqual([null, ""]);
  await pass(1000);
  expect([flow().task, flow().note]).toEqual([null, YES]);
  cleanup();
  const again = await reload({ "/tasks/t1": tooLate() });
  expect([again.flow().task, again.flow().note, localStorage.getItem(KEY)]).toEqual([null, YES, null]);
});

test("a call that is gone is forgotten, and without internet we keep it", async () => {
  await reload({ "/tasks/t1": problem(404, "I can't find that task.") });
  expect(localStorage.getItem(KEY)).toBeNull();
  cleanup();
  await reload({ "/tasks/t1": offline });
  await pass(5000);
  expect(localStorage.getItem(KEY)).toBe("t1");
});

test("a simulated call is never remembered", async () => {
  vi.stubGlobal("fetch", fakeBackend({ "/helpers": [], "/tasks": task(), "/tasks/t1/actions call": calling() }).fetch);
  const { result } = renderHook(() => useHouse());
  await pass();
  await act(() => result.current.approve(DETAILS) as unknown as Promise<void>);
  await pass(5000);
  expect([result.current.task?.status, localStorage.getItem(KEY)]).toEqual(["calling", null]);
});

test("the screens say when a real phone rings", async () => {
  vi.useRealTimers();
  const plan = { helper: ASHA, day: "2026-12-29", arrive_at: "18:00:00", occasion: null, people: null };
  const backend = fakeBackend({
    "/helpers": [ASHA],
    "/plans": { jobs: [{ ...plan, assumptions: [], questions: [], saved: false }], notes: [], language: "English" },
    "/tasks": waiting(),
    "/tasks/t1/actions call": realCall(),
    "/tasks/t1/actions stop": { ...cancelled(), headline: "Stopped." },
    [ASK]: realCall(),
  });
  vi.stubGlobal("fetch", backend.fetch);
  window.scrollTo = () => {};
  render(<App />);
  await screen.findByText("Real phone calls");
  expect(screen.queryByText("Demo. No phone rings.")).toBeNull();
  // Nobody from the made-up home. Their names would stop at "not in your helper list".
  expect(screen.queryByText("Or try one of these")).toBeNull();
  expect(screen.queryByText(/Sunita|Lakshmi|Ramesh/)).toBeNull();

  fireEvent.change(screen.getByLabelText("Who should come, and when?"), { target: { value: "Asha 6 baje" } });
  fireEvent.click(screen.getByRole("button", { name: "Make a plan" }));
  await screen.findByText("This is a real call. Asha's phone will ring.");
  fireEvent.click(screen.getByRole("button", { name: "Yes, call Asha" }));

  await screen.findByText("Real phone call. In Hindi");
  expect(screen.queryByText(/simulated/i)).toBeNull();
  expect(screen.queryByLabelText("You are Asha. What do you say?")).toBeNull();

  // Their words, while we check them. There is a way out here too.
  backend.routes[ASK] = realCall({ reply: HERS_REPLY });
  await screen.findByText(HERS_REPLY, undefined, { timeout: 3000 });
  screen.getByText("Checking if that's a real yes");
  backend.routes[ASK] = cancelled({ reply: HERS_REPLY });
  fireEvent.click(screen.getByRole("button", { name: "Stop waiting" }));
  await screen.findByRole("heading", { name: "Stopped." });
  screen.getByRole("heading", { name: "The call may still be going on" });
});
