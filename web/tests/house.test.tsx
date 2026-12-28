import { act, cleanup, fireEvent, render, renderHook, screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { App } from "@/components/App";
import { House, howFar } from "@/components/House";
import type { Helper, Plan, Task } from "@/lib/api";
import { sceneFor } from "@/lib/scene";
import { TALK } from "@/lib/talk";
import { draftOf, type Job, useHouse } from "@/lib/useHouse";

import { call, later, PLAN, problem, SUNITA, task, verdict } from "./fakes";

const person = (id: string, name: string, role: string): Helper => ({
  ...SUNITA,
  id,
  name,
  role,
  language: "Hindi",
});
const REKHA = person("h2", "Rekha", "cook");
const LAKSHMI = person("h3", "Lakshmi", "maid");
const RAMESH = person("h4", "Ramesh", "driver");
const HELPERS = [SUNITA, REKHA, LAKSHMI, RAMESH];

const planFor = (helper: Helper, changes: Partial<Plan> = {}): Plan => ({
  ...PLAN,
  helper,
  ...changes,
});
const HOUSE = [
  planFor(SUNITA),
  planFor(LAKSHMI, { arrive_at: "16:00:00", occasion: "cleaning", people: null }),
  planFor(RAMESH, { arrive_at: "19:00:00", occasion: "station drop", people: null }),
];

/** A backend that remembers its tasks, and every call that was really placed. */
function backend(plans: Plan[], notes: string[] = []) {
  const tasks = new Map<string, Task>();
  const placed: string[] = [];
  const stopped: string[] = [];
  const world = {
    placed,
    stopped,
    /** Do what is asked, but lose the answer. */
    losing: false,
    /** Wait for this before answering a reply. */
    judging: Promise.resolve(),
    /** The same, before a call is started. */
    starting: Promise.resolve(),
  };

  function change(old: Task, changes: Partial<Task>) {
    const next = { ...old, ...changes, version: old.version + 1 };
    tasks.set(old.id, next);
    return next;
  }

  function place(old: Task, helper: Helper) {
    placed.push(helper.name);
    const id = `c${old.calls.length + 1}`;
    return change(old, {
      status: "calling",
      helper,
      options: [{ action: "stop", label: "Stop the call" }],
      calls: [...old.calls, call({ id, helper })],
    });
  }

  function press(old: Task, body: { action: string; version: number }) {
    if (body.version !== old.version) return problem(409, "It moved on.")();
    if (body.action === "stop") {
      stopped.push(old.helper.name);
      return change(old, { status: "cancelled", options: [], headline: "Stopped." });
    }
    return place(old, body.action === "call_backup" ? REKHA : old.helper);
  }

  async function answer(old: Task, reply: string) {
    const last = old.calls.at(-1)!;
    const yes = reply === "yes";
    await world.judging;
    const now = tasks.get(old.id)!;
    const outcome = yes ? "confirmed" : reply === "no" ? "declined" : "unclear";
    const done = { ...last, reply, ended_at: "now", verdict: verdict(outcome) };
    const calls = [...old.calls.slice(0, -1), done];
    // A call that was stopped stays stopped.
    if (now.status !== "calling") return change(now, { calls });
    return change(now, {
      calls,
      status: yes ? "confirmed" : reply === "no" ? "awaiting_backup_approval" : "needs_decision",
      headline: yes ? "Sorted." : `Not yet, ${last.helper.name}.`,
      says: { Hindi: "हिन्दी में", English: "Not yet." },
      options: yes ? [] : [{ action: "stop", label: "Stop here" }],
    });
  }

  async function handle(path: string, body: any) {
    if (path === "/helpers") return HELPERS;
    if (path === "/plans") return { jobs: plans, notes, language: "Hindi" };
    if (path === "/tasks") {
      await world.starting;
      const helper = HELPERS.find((item) => item.id === body.helper_id)!;
      const { id, day, arrive_at, occasion, people } = body;
      if (!tasks.has(id)) tasks.set(id, task({ id, helper, day, arrive_at, occasion, people }));
      return tasks.get(id);
    }
    const [, , id, what] = path.split("/");
    const old = tasks.get(id);
    if (!old) return problem(404, "Not found")();
    if (what === "actions") return press(old, body);
    if (what === "calls") return answer(old, body.reply);
    return old;
  }

  vi.stubGlobal("fetch", async (url: string, init: RequestInit) => {
    const { losing } = world;
    const body = init.body ? JSON.parse(String(init.body)) : {};
    const data = await handle(url.replace("/api", ""), body);
    if (losing) throw new TypeError("Failed to fetch");
    return data instanceof Response ? data : Response.json(data);
  });
  return world;
}

async function start(plans: Plan[] = HOUSE, notes?: string[]) {
  const world = backend(plans, notes);
  const { result } = renderHook(() => useHouse());
  await act(() => result.current.ask("everyone"));
  const house = () => result.current;
  const calls = async (index: number, ...replies: string[]) => {
    await act(async () => house().call(index));
    for (const reply of replies) await act(() => house().answer({ reply }));
  };
  return { world, house, calls, back: () => act(async () => house().back()) };
}

const far = (house: () => ReturnType<typeof useHouse>) => howFar(house().jobs, TALK.English).join(" ").trim();
const scene = (house: () => ReturnType<typeof useHouse>) => {
  const { task, moment, jobs } = house();
  return sceneFor(task, moment, jobs);
};

beforeEach(() => vi.useFakeTimers());
afterEach(() => {
  cleanup();
  localStorage.clear();
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

test("the results are told in the language of the request, also after starting over", async () => {
  const { house } = await start();
  expect(house().listener.language).toBe("Hindi");
  act(() => house().startAgain());
  expect(house().listener.language).toBe("Hindi");
});

test("the whole house, with a no and the backup in the middle", async () => {
  const { world, house, calls, back } = await start();
  expect([house().isHouse, house().plan, far(house)]).toEqual([
    true,
    null,
    "Is this right? 3 calls, one at a time. I only call with your OK.",
  ]);
  expect(world.placed).toEqual([]);

  await calls(0, "no");
  expect(scene(house)).toMatchObject({ floor: "fallen", car: true });
  await act(() => house().press("call_backup"));
  await act(() => house().answer({ reply: "yes" }));
  await back();
  expect(far(house)).toBe("1 of 3 confirmed Lakshmi and Ramesh are still open.");
  expect(scene(house)).toMatchObject({
    ...{ floor: "set", walls: "set", roof: "set", dark: true, festive: false },
    lights: { cook: true, maid: false, driver: false },
  });

  await calls(1, "yes");
  await back();
  expect(far(house)).toBe("2 of 3 confirmed Ramesh is still open.");
  expect(scene(house)).toMatchObject({ festive: false, lights: { maid: true, driver: false } });

  await calls(2, "yes");
  await back();
  expect(far(house)).toBe("House ready. 3\u00a0of\u00a03 confirmed.");
  expect(scene(house)).toMatchObject({
    ...{ floor: "set", walls: "set", roof: "set", dark: true, festive: true },
    lights: { cook: true, maid: true, driver: true },
  });
  expect(world.placed).toEqual(["Sunita", "Rekha", "Lakshmi", "Ramesh"]);
  expect(world.stopped).toEqual([]);
});

test("the driver's lights stay on while you decide about someone else", async () => {
  const { house, calls, back } = await start();
  await calls(0, "no");
  expect(scene(house).lights.driver).toBe(false);
  await back();
  await calls(2, "yes");
  await back();
  await calls(1, "no");
  expect(scene(house)).toMatchObject({ floor: "fallen", car: true, lights: { driver: true } });
});

test("a vague answer never counts", async () => {
  const { house, calls, back } = await start();
  await calls(0, "Haan, dekhti hoon");
  await back();
  expect(far(house)).toBe("0 of 3 confirmed Sunita, Lakshmi and Ramesh are still open.");
  expect(scene(house)).toMatchObject({ festive: false, lights: { cook: false } });
});

test("going back and opening the same helper again never calls or stops anyone", async () => {
  const { world, house, calls, back } = await start();
  await calls(0, "no");
  const before = house().task;
  await back();
  act(() => house().show(0));
  expect(house().task).toEqual(before);
  await back();
  // The list has no "Call" for someone we already called.
  await act(async () => house().call(0));
  expect(house().task).toBeNull();
  expect([world.placed, world.stopped]).toEqual([["Sunita"], []]);
});

test("two taps in one moment place one call", async () => {
  const { world, house } = await start();
  await act(async () => {
    house().call(0);
    house().call(0);
    house().call(1);
  });
  expect(world.placed).toEqual(["Sunita"]);
  expect(house().task?.helper.name).toBe("Sunita");
});

test("you can't leave a call that is still on", async () => {
  const { world, house, calls, back } = await start();
  await calls(0);
  await back();
  expect(house().task?.status).toBe("calling");
  await act(() => house().stop());
  await back();
  expect(house().jobs[0].task?.status).toBe("cancelled");
  // After a stop you see the plan again, and only your tap calls.
  act(() => house().show(0));
  expect([house().task, house().plan?.helper?.name]).toEqual([null, "Sunita"]);
  expect(world.placed).toEqual(["Sunita"]);
});

test("start over stops everything that is still open, and leaves a yes alone", async () => {
  const { world, house, calls, back } = await start();
  await calls(2, "yes");
  await back();
  await calls(0, "no");
  await back();
  await calls(1);
  await act(async () => house().startAgain());
  expect(world.stopped.sort()).toEqual(["Lakshmi", "Sunita"]);
  expect([house().jobs, house().task, house().isHouse]).toEqual([[], null, false]);
});

test("start over from the list stops the calls that wait for a decision", async () => {
  const { world, house, calls, back } = await start();
  await calls(0, "no");
  await back();
  await act(async () => house().startAgain());
  expect(world.stopped).toEqual(["Sunita"]);
});

test("a lost answer never places a second call to the same helper", async () => {
  const { world, house, calls } = await start();
  world.losing = true;
  await calls(0);
  // A second try for the plan, and one more to see what became of it.
  await act(() => vi.advanceTimersByTimeAsync(2000));
  expect([house().task, house().error]).toEqual([null, expect.stringContaining("can't reach")]);
  world.losing = false;
  await calls(0);
  expect(house().task?.status).toBe("calling");
  expect(world.placed.filter((name) => name === "Sunita")).toHaveLength(1);
});

test("after a lost answer the next helper waits until that call is stopped", async () => {
  const world = backend(HOUSE);
  const { result } = renderHook(() => useHouse());
  await act(() => result.current.ask("everyone"));
  const real = globalThis.fetch;
  // The call to Sunita is placed, and from then on we hear nothing.
  vi.stubGlobal("fetch", async (url: string, init: RequestInit) => {
    const answer = await real(url, init);
    if (url !== "/api/tasks") throw new TypeError("Failed to fetch");
    return answer;
  });
  const calls = async (index: number) => {
    await act(async () => result.current.call(index));
    await act(() => vi.advanceTimersByTimeAsync(1000));
  };
  await calls(0);
  expect(world.placed).toEqual(["Sunita"]);

  await calls(1);
  expect(world.placed).toEqual(["Sunita"]);

  vi.stubGlobal("fetch", real);
  await act(async () => result.current.call(1));
  expect([world.stopped, world.placed]).toEqual([["Sunita"], ["Sunita", "Lakshmi"]]);
});

test("a yes that comes in after stopping and going back is not lost", async () => {
  const { world, house, calls, back } = await start();
  await calls(0);
  let finish = () => {};
  world.judging = new Promise((resolve) => (finish = resolve));
  act(() => void house().answer({ reply: "yes" }));
  await act(() => house().stop());
  await back();
  expect(house().task).toBeNull();
  finish();
  await act(() => vi.advanceTimersByTimeAsync(0));
  expect(house().note).toContain("Sunita had already said yes");
  expect(far(house)).toContain("0 of 3");
});

test("a missing time is filled in first, and going back keeps it", async () => {
  const question = "What time should they come?";
  const noTime = planFor(RAMESH, { arrive_at: null, questions: [question] });
  const { world, house, back } = await start([PLAN, noTime]);
  await act(async () => house().call(1));
  expect([house().task, world.placed]).toEqual([null, []]);

  act(() => house().show(1));
  await back();
  expect(house().jobs[1].plan).toEqual(noTime);

  act(() => house().show(1));
  await act(async () => house().back({ ...draftOf(noTime), arrive_at: "19:00" }));
  expect(house().jobs[1].plan).toMatchObject({ arrive_at: "19:00", questions: [] });
  expect(world.placed).toEqual([]);
  await act(async () => house().call(1));
  expect(world.placed).toEqual(["Ramesh"]);
});

test("a time that has passed stays a question until the day or time changes", async () => {
  const question = "That time has already passed. When should they come?";
  const past = planFor(RAMESH, { questions: [question] });
  const { house } = await start([PLAN, past]);
  const change = async (changes: object) => {
    act(() => house().show(1));
    await act(async () => house().back({ ...draftOf(house().jobs[1].plan), ...changes }));
    return house().jobs[1].plan.questions;
  };
  expect(await change({ people: 6 })).toEqual([question]);
  expect(await change({ day: "2026-12-28" })).toEqual([]);
});

test("everyone in the request is called in the language that was picked", async () => {
  const { house } = await start();
  await act(() => house().ask("everyone", "Tamil"));
  expect(house().jobs.map((job) => draftOf(job.plan).language)).toEqual(Array(3).fill("Tamil"));

  const one = await start([planFor(SUNITA)]);
  await act(() => one.house().ask("Sunita", "Odia"));
  expect(one.house().plan?.helper).toEqual({ ...SUNITA, language: "Odia" });
});

test("the list says who is being called, until the call is there", async () => {
  const { world, house } = await start();
  expect(house().calling).toBeNull();
  const starting = later<void>();
  world.starting = starting.wait();
  act(() => house().call(1));
  expect(house().calling).toBe(1);
  render(<House {...house()} onCall={vi.fn()} onOpen={vi.fn()} onStartAgain={vi.fn()} />);
  screen.getByRole("button", { name: "Calling Lakshmi", busy: true });
  screen.getByRole("button", { name: "Call Ramesh", busy: false });

  await act(async () => starting.finish());
  expect([house().task?.status, house().calling]).toEqual(["calling", null]);
});

test("a change to a plan that was stopped makes it a new plan", async () => {
  const { house, calls, back } = await start();
  await calls(0);
  await act(() => house().stop());
  await back();
  act(() => house().show(0));
  const draft = { ...draftOf(HOUSE[0]), helper_id: "h2", language: "Tamil" };
  await act(async () => house().back(draft));
  expect(house().jobs[0].task).toBeNull();
  expect(house().jobs[0].plan.helper).toMatchObject({ name: "Rekha", language: "Tamil" });
});

test("one helper goes straight to the plan, with everything to look at", async () => {
  const { house, back } = await start([planFor(SUNITA, { assumptions: ["6 PM"] })], ["And Rekha?"]);
  expect(house().isHouse).toBe(false);
  expect(house().plan?.assumptions).toEqual(["6 PM", "And Rekha?"]);
  await back();
  expect(house().plan).not.toBeNull();
});

test("the list only offers a call when nothing is missing", () => {
  const jobs: Job[] = [
    { plan: HOUSE[0], task: null },
    { plan: planFor(RAMESH, { day: null, questions: ["Which day should they come?"] }), task: null },
    { plan: HOUSE[1], task: task({ status: "confirmed", helper: LAKSHMI, arrive_at: "16:30" }) },
    { plan: planFor(REKHA, { questions: ["That time has already passed."] }), task: null },
  ];
  const onCall = vi.fn();
  const props = { onOpen: vi.fn(), onStartAgain: vi.fn(), busy: false, calling: null };
  render(<House jobs={jobs} notes={["Look here"]} onCall={onCall} {...props} />);
  const names = screen
    .getAllByRole("button")
    .map((button) => button.getAttribute("aria-label") ?? button.textContent);
  expect(names).toEqual([
    "Call Sunita",
    "Change, Sunita",
    "Fill it in, Ramesh",
    "See the call, Lakshmi",
    "Fill it in, Rekha",
    "Start over",
  ]);
  screen.getByText("Which day should they come?");
  screen.getByText("Look here");
  fireEvent.click(screen.getByRole("button", { name: "Call Sunita" }));
  expect(onCall).toHaveBeenCalledWith(0);
});

test("with a single helper the house looks like before", () => {
  const done = task({ status: "confirmed" });
  const { floor, roof, lights, car } = sceneFor(done, "talking", [{ plan: PLAN, task: done }]);
  expect([floor, roof, lights.cook, lights.maid, car]).toEqual(["set", "set", true, true, false]);
  const driver = task({ status: "confirmed", helper: RAMESH });
  expect(sceneFor(driver, "talking")).toMatchObject({ car: true, festive: true, lights: { driver: true } });
});

test("until we hear them, the results are told in the language of the screen", () => {
  backend([]);
  const { result, rerender } = renderHook((screen: string) => useHouse(screen), { initialProps: "Hindi" });
  expect(result.current.listener.language).toBe("Hindi");
  rerender("English");
  expect(result.current.listener.language).toBe("English");
});

/** The whole page, with a real clock, because its screens fade in and out. */
function openPage(plans: Plan[]) {
  vi.useRealTimers();
  vi.stubGlobal("scrollTo", () => {});
  vi.stubGlobal("matchMedia", () => ({ matches: true, addEventListener() {}, addListener() {} }));
  const world = backend(plans);
  render(<App />);
  const press = async (name: string | RegExp) =>
    fireEvent.click(await screen.findByRole("button", { name }, { timeout: 4000 }));
  return { world, press };
}

test("clicking through the page: call, a yes, and back to the list", async () => {
  const { world, press } = openPage(HOUSE);
  await press(/Lakshmi 4 baje/);
  // The first screen has a "Call Lakshmi" too.
  await screen.findByText("Is this right?", {}, { timeout: 4000 });
  await press("Call Lakshmi");
  fireEvent.change(await screen.findByLabelText(/You are Lakshmi/, {}, { timeout: 4000 }), {
    target: { value: "yes" },
  });
  await press("Send");
  await press("Back to everyone");
  await screen.findByText(/1 of 3 confirmed/);
  await press("Change, Ramesh");
  fireEvent.change(await screen.findByLabelText("Another time"), { target: { value: "20:15" } });
  await press("Back to everyone");
  await screen.findByText(/8:15/);
  expect(world.placed).toEqual(["Lakshmi"]);
}, 15_000);

test("the picked language also counts for a helper we still have to ask about", async () => {
  const { press } = openPage([planFor(SUNITA, { helper: null, questions: ["Who should I call?"] })]);
  const choose = async () =>
    fireEvent.click(await screen.findByRole("radio", { name: "Sunita" }, { timeout: 4000 }));
  await press("தமிழ்");
  await choose();
  screen.getByText("Cook, speaks Tamil");

  // The next request starts without it.
  await press("Start over");
  await press(/Sunita ko bol do/);
  await choose();
  screen.getByText("Cook, speaks Marathi");
}, 15_000);

test("straight from the list of helpers: a time, a yes, and their light stays on", async () => {
  const { world, press } = openPage([]);
  await press("Call Lakshmi");
  expect((await screen.findByRole("heading", { level: 1 })).textContent).toBeTruthy();
  await screen.findByText("What time should Lakshmi come?", {}, { timeout: 4000 });
  fireEvent.click(screen.getByRole("radio", { name: "4 PM" }));
  await press("Yes, call Lakshmi");
  fireEvent.change(await screen.findByLabelText(/You are Lakshmi/, {}, { timeout: 4000 }), {
    target: { value: "yes" },
  });
  await press("Send");
  await press("Plan something else");
  await press("Change Lakshmi");
  expect(world.placed).toEqual(["Lakshmi"]);
  // She is booked for tomorrow, so that is where we start.
  await screen.findByText("What time should Lakshmi come?", {}, { timeout: 4000 });
  expect(screen.getByRole<HTMLInputElement>("radio", { name: "Tomorrow" }).checked).toBe(true);
}, 15_000);

test("with the language of the screen you also pick the one for the results", async () => {
  const { press } = openPage([PLAN]);
  await press(/Sunita ko bol do/);
  await press("Yes, call Sunita");
  fireEvent.change(await screen.findByLabelText(/You are Sunita/, {}, { timeout: 4000 }), {
    target: { value: "maybe" },
  });
  await press("Send");
  // The request was in Hindi, on an English screen.
  await screen.findByRole("heading", { name: "हिन्दी में", level: 1 }, { timeout: 4000 });
  await press("हिन्दी में दिखाएं");
  await press("Show in English");
  await screen.findByRole("heading", { name: "Not yet, Sunita.", level: 1 });
}, 15_000);

test("on the first screen every booked helper has a light, and the driver's car is there", () => {
  const { lights, car, dark, festive, walls } = sceneFor(null, "ringing", [], ["driver", "cook"]);
  expect([lights, car, dark, festive, walls]).toEqual([
    { cook: true, maid: false, driver: true },
    ...[true, true, false, "set"],
  ]);
  expect(sceneFor(null, "ringing")).toMatchObject({ car: false, lights: { cook: false }, roof: "set" });
});

test("the top row stays in sight, and gets a background once the page moves under it", async () => {
  openPage(HOUSE);
  const top = await screen.findByRole("banner");
  expect(top.className).toBe("top");
  Object.defineProperty(window, "scrollY", { value: 300, configurable: true });
  fireEvent.scroll(window);
  expect(top.className).toBe("top scrolled");
  Object.defineProperty(window, "scrollY", { value: 0, configurable: true });
  fireEvent.scroll(window);
  expect(top.className).toBe("top");
});
