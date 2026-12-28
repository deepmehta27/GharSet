import { act, cleanup, fireEvent, render, renderHook, screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { App } from "@/components/App";
import { useHouse } from "@/lib/useHouse";

import { ASHA, call, DETAILS, fakeBackend, later, offline, problem, realCall, task, verdict } from "./fakes";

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

beforeEach(() => vi.useFakeTimers());
afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

test("a real call has no pretend ringing or voice, and we ask until it is over", async () => {
  const { backend, asked, flow } = await start({});
  await pass(5000);
  expect([flow().task?.status, flow().yourTurn, asked()]).toEqual(["calling", false, 2]);
  expect(backend.sent.some((name) => name.includes("voice") || name.includes("simulate"))).toBe(false);

  backend.routes[ASK] = sorted();
  await pass(1000);
  expect([flow().task?.status, asked()]).toEqual(["confirmed", 3]);
  await pass(60_000);
  expect(asked()).toBe(3);
});

test("we show their words right away and have them judged without a pause", async () => {
  const slow = later<unknown>();
  const { backend, asked, flow } = await start({ [ASK]: realCall({ reply: "Haan, 6 baje" }) });
  await pass(1999);
  expect(asked()).toBe(0);
  backend.routes[ASK] = () => ((backend.routes[ASK] = slow.wait), realCall({ reply: "Haan, 6 baje" }));
  await pass(1);
  await pass(1);
  expect([flow().task?.calls[0].reply, flow().moment, asked()]).toEqual(["Haan, 6 baje", "thinking", 2]);
  slow.finish(sorted());
  await pass();
  expect(flow().task?.status).toBe("confirmed");
});

test("if another tab is judging their words, we ask as calmly as before", async () => {
  const { asked } = await start({ [ASK]: realCall({ reply: "Haan, 6 baje" }) });
  await pass(2000);
  await pass(1);
  expect(asked()).toBe(2);
  await pass(6000);
  expect(asked()).toBe(5);
});

test("we never ask twice at the same time, because the answer may cost money", async () => {
  const slow = later<unknown>();
  const { asked, flow } = await start({ [ASK]: slow.wait });
  await pass(40_000);
  expect(asked()).toBe(1);
  slow.finish(sorted());
  await pass();
  expect(flow().task?.status).toBe("confirmed");
});

test("a lost answer is nothing to worry about, and a real problem is shown until it is over", async () => {
  const { backend, flow } = await start({ [ASK]: offline });
  await pass(5000);
  expect([flow().error, flow().task?.status]).toEqual(["", "calling"]);
  backend.routes[ASK] = problem(503, "Sarvam is not answering right now. Please try again.");
  await pass(5000);
  expect(flow().error).toContain("Sarvam is not answering");
  backend.routes[ASK] = realCall();
  await pass(5000);
  expect([flow().error, flow().task?.status]).toEqual(["", "calling"]);
});

test("whoever leaves during a real call hears that the phone still rings", async () => {
  const headline = "Stopped, but I can't hang up a real call. Please tell Asha yourself.";
  const { asked, flow } = await start({
    "/tasks/t1/actions stop": { ...realCall(), version: 9, status: "cancelled", options: [], headline },
  });
  act(() => flow().startAgain());
  await pass();
  expect([flow().task, flow().note]).toEqual([null, headline]);
  await pass(30_000);
  expect(asked()).toBe(0);
});

test("the screens say when a real phone rings", async () => {
  vi.useRealTimers();
  const plan = { helper: ASHA, day: "2026-12-29", arrive_at: "18:00:00", occasion: null, people: null };
  const backend = fakeBackend({
    "/helpers": [ASHA],
    "/plans": { jobs: [{ ...plan, assumptions: [], questions: [], saved: false }], notes: [], language: "English" },
    "/tasks": waiting(),
    "/tasks/t1/actions call": realCall(),
    "/tasks/t1/actions stop": { ...realCall(), version: 9, status: "cancelled", options: [], headline: "Stopped." },
  });
  vi.stubGlobal("fetch", backend.fetch);
  window.scrollTo = () => {};
  render(<App />);
  await screen.findByText("Real phone calls");
  expect(screen.queryByText("Demo. No phone rings.")).toBeNull();

  fireEvent.change(screen.getByLabelText("Who should come, and when?"), { target: { value: "Asha 6 baje" } });
  fireEvent.click(screen.getByRole("button", { name: "Make a plan" }));
  await screen.findByText("This is a real call. Asha's phone will ring.");
  fireEvent.click(screen.getByRole("button", { name: "Yes, call Asha" }));

  await screen.findByText("Real phone call. In Hindi");
  expect(screen.queryByText(/simulated/i)).toBeNull();
  expect(screen.queryByLabelText("You are Asha. What do you say?")).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "Stop waiting" }));
  await screen.findByRole("heading", { name: "Stopped." });
});
