import { readFileSync } from "node:fs";

import { act, cleanup, fireEvent, render, renderHook, screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { App } from "@/components/App";
import { Ask } from "@/components/Ask";
import { CheckPlan } from "@/components/CheckPlan";
import { House } from "@/components/House";
import { RealCall } from "@/components/RealCall";
import { OnCall } from "@/components/OnCall";
import { Result } from "@/components/Result";
import { firstScreen } from "@/lib/firstScreen";
import * as hindi from "@/lib/hindi";
import type { Scene } from "@/lib/stage";
import { TALK, TalkProvider } from "@/lib/talk";
import { useBoard } from "@/lib/useBoard";
import { useScreen } from "@/lib/useScreen";
import { dayFromToday } from "@/lib/words";

import { ASHA, call, calling, PLAN, realCall, SUNITA, task, verdict } from "./fakes";

const asked = vi.hoisted(() => ({ cookie: "", language: "" }));
vi.mock("next/headers", () => ({
  cookies: async () => ({ get: () => (asked.cookie ? { value: asked.cookie } : undefined) }),
  headers: async () => new Headers({ "accept-language": asked.language }),
}));

// One tap on the microphone hears this at once.
const heard = vi.hoisted(() => ({ text: "सुनीता को बुलाओ", language: "Hindi" as string | null }));
vi.mock("@/lib/useMic", () => ({
  useMic: (_: unknown, use: (said: typeof heard) => void) => ({
    ...{ state: "off", error: "", possible: true, open: () => {}, cancel: () => {} },
    tap: () => use(heard),
  }),
}));
vi.mock("@/components/Stage", () => ({
  Stage: ({ scene }: { scene: Scene }) => <output>{JSON.stringify(scene.lights)}</output>,
}));

const forgetCookie = () => (document.cookie = "screen=; path=/; max-age=0");
beforeEach(() => {
  localStorage.clear();
  forgetCookie();
});
afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

const plain = (text: string) => text.replace(/\u00a0/g, " ");

test("the example names the helper who is there", () => {
  expect(TALK.English.home.example("Asha")).toBe("“Asha should come at 6 tomorrow”");
  expect(TALK.Hindi.home.example("Sunita")).toBe("“सुनीता कल शाम 6 बजे आए”");
});

test("every message we translate is one that the code really sends", () => {
  const files = ["plan", "photo", "task", "limits", "sarvam", "voice_api", "tasks_api"].map((name) =>
    readFileSync(`../backend/app/${name}.py`, "utf8"),
  );
  const ours = ["api.ts", "useFlow.ts", "useHouse.ts", "useMic.ts", "photo.ts"].map((name) =>
    readFileSync(`lib/${name}`, "utf8"),
  );
  // Long texts are cut over two lines in Python.
  const code = [...files, ...ours].join("\n").replace(/"\s*\n\s*f?"/g, "");
  const unknown = Object.keys(hindi.MESSAGES).filter((message) => {
    // The limits have their second sentence in a gap of their own.
    const parts = message.split(/\{\w+\}|(?<=today\.) |(?<=ask them\.) |(?<=it yourself\.) |(?<=OK, )/).map((part) => part.trim());
    return !parts.every((part) => code.includes(part));
  });
  expect(unknown).toEqual([]);
});

test.each([
  ["Lakshmi is not in your helper list. Who should I call?", "Lakshmi आपकी लिस्ट में नहीं है। किसे फोन करूं?"],
  ["You didn't name anyone, so I picked Sunita, your cook.", "आपने नाम नहीं लिया, इसलिए मैंने सुनीता को चुना।"],
  ["I took the time as 6:30 PM.", "मैंने समय शाम 6:30 बजे माना है।"],
  ["Is 12 in the morning or the evening?", "12 बजे सुबह या शाम?"],
  [
    "You said 12 PM once, so I used it for Sunita, Lakshmi and Ramesh.",
    "आपने दोपहर 12 बजे एक ही बार कहा, इसलिए मैंने वही समय सुनीता, लक्ष्मी और रमेश के लिए लिया।",
  ],
  ["OK, on Monday at 12 AM", "हां, सोमवार रात 12 बजे ठीक है"],
  ["Call Rekha", "रेखा को फोन करें"],
  ["Call Sunita again to fix Friday, 7 PM", "सुनीता को फिर फोन करें, शुक्रवार शाम 7 बजे पक्का करने के लिए"],
  ["“लक्ष्मी - 4 बजे, सफाई”: is that 4 or 5?", "“लक्ष्मी - 4 बजे, सफाई”: सही क्या है, 4 या 5?"],
  ["Something brand new.", "Something brand new."],
])("“%s” in Hindi", (english, wanted) => {
  expect(plain(hindi.inHindi(english))).toBe(wanted);
});

test("days and times are said like on the phone", () => {
  const times = ["03:59", "04:00", "11:45", "12:00", "15:59", "16:00", "19:30", "20:00", "00:00"];
  expect(times.map(hindi.time)).toEqual([
    "रात 3:59 बजे",
    "सुबह 4 बजे",
    "सुबह 11:45 बजे",
    "दोपहर 12 बजे",
    "दोपहर 3:59 बजे",
    "शाम 4 बजे",
    "शाम 7:30 बजे",
    "रात 8 बजे",
    "रात 12 बजे",
  ]);
  // And a time never breaks over two lines.
  expect(hindi.inHindi("I took the time as 6 PM.")).toContain("शाम 6\u00a0बजे");
  expect([0, 1, 2].map((days) => hindi.day(dayFromToday(days)))).toEqual(["आज", "कल", "परसों"]);
  vi.useFakeTimers({ now: new Date("2026-12-20T12:00:00Z") });
  expect(["2026-12-26", "2026-12-27"].map(hindi.day)).toEqual(["शनिवार", "रविवार"]);
});

const nothing = () => {};
const SAYS = { Hindi: "सुनीता ने कल शाम 7 बजे आने को कहा है। क्या यह ठीक है?", English: "Is that OK?" };
const offered = task({
  status: "needs_decision",
  headline: "Sunita can come at 7 PM.",
  options: [
    { action: "accept_offer", label: "OK, at 7 PM" },
    { action: "call_backup", label: "Call Rekha" },
    { action: "stop", label: "Stop here" },
  ],
  can_say_yes: true,
  says: SAYS,
  calls: [
    call({ id: "c0", ended_at: "x", result: "no_answer" }),
    call({ ended_at: "x", verdict: verdict("counter_offer", [["Same day and time", false, "They said 7 PM"]]) }),
  ],
});
const result = { onLanguage: nothing, asked: false, onPress: nothing, onStartAgain: nothing };
const onCall = { yourTurn: false, saying: null, onAnswer: nothing, onStop: nothing };
const plan = { helpers: [SUNITA], busy: false, onApprove: nothing, onStartAgain: nothing };
const missing = { helper: null, day: null, arrive_at: null, questions: ["Who should I call?", "Which day should they come?"] };
const jobs = [
  { plan: PLAN, task: null },
  { plan: { ...PLAN, ...missing }, task: null },
  { plan: PLAN, task: offered },
];
const SCREENS = {
  home: <Ask helpers={[SUNITA]} board={{ h1: { day: dayFromToday(1), time: "18:00" } }} busy={false} onAsk={nothing} onPick={nothing} onHeard={nothing} />,
  plan: <CheckPlan {...plan} plan={PLAN} onBack={nothing} />,
  "plan for a real call": <CheckPlan {...plan} helpers={[{ ...ASHA, name: "Sunita" }]} plan={{ ...PLAN, helper: { ...ASHA, name: "Sunita" } }} />,
  "plan, still open": <CheckPlan {...plan} plan={{ ...PLAN, ...missing }} />,
  list: <House jobs={jobs} notes={["I may have missed someone. Please check."]} busy={false} calling={null} onCall={nothing} onOpen={nothing} onStartAgain={nothing} />,
  ringing: <OnCall {...onCall} task={calling()} moment="ringing" busy={false} />,
  call: <OnCall {...onCall} task={calling()} moment="talking" busy={false} />,
  thinking: <OnCall {...onCall} task={calling()} moment="thinking" busy />,
  "real call": <RealCall task={realCall({ helper: SUNITA })} onStop={nothing} />,
  "real call, judging": <RealCall task={realCall({ helper: SUNITA, reply: "हां" })} onStop={nothing} />,
  "real call, no idea": (
    <Result
      {...result}
      task={task({ status: "failed", options: [], headline: "I don't know how the call to Sunita went. Please ask them. There is no one else to call.", calls: [call({ simulated: false, ended_at: "x", result: "unknown" })] })}
      language="Hindi"
      busy={false}
    />
  ),
  answer: <Result {...result} task={offered} language="Hindi" busy={false} />,
  sure: <Result {...result} task={{ ...offered, status: "confirmed", options: [], says: {}, headline: "Stopped. No one is booked." }} language="Hindi" busy={false} />,
};

test.each(Object.keys(SCREENS) as (keyof typeof SCREENS)[])("no English is left on “%s” in Hindi", (name) => {
  const { container } = render(<TalkProvider value={TALK.Hindi}>{SCREENS[name]}</TalkProvider>);
  // What people said or can say, and the names of the languages, are not ours to translate.
  const page = container.cloneNode(true) as HTMLElement;
  page.querySelectorAll(".samples > button, .chips > button, .spoken, .tell select").forEach((item) => item.remove());
  const labels = [...page.querySelectorAll("[aria-label], [placeholder]")].flatMap((item) => [
    item.getAttribute("aria-label") ?? "",
    item.getAttribute("placeholder") ?? "",
  ]);
  const text = [page.textContent, ...labels].join(" ").replace(/Sarvam|Mayura|\bAI\b/g, "");
  expect(text.match(/[A-Za-z]{2,}/g) ?? []).toEqual([]);
  expect(text).toMatch(/[\u0900-\u097f]{3}/);
});

test("the answer says it once, with what you asked for, and a yes and a no", () => {
  render(<TalkProvider value={TALK.Hindi}>{SCREENS.answer}</TalkProvider>);
  expect(screen.getAllByText(SAYS.Hindi)).toHaveLength(1);
  screen.getByText(/^आपने .*शाम 6 बजे कहा था।$/);
  const buttons = screen.getAllByRole("button").map((button) => plain(button.textContent!));
  expect(buttons).toEqual(["बोलें", "हां, शाम 7 बजे ठीक है", "रेखा को फोन करें", "नहीं, रहने दें"]);
});

test("a day in the middle of an English sentence is written like one", () => {
  expect(TALK.English.result.asked("Tomorrow, 6 PM")).toBe("You asked for tomorrow, 6 PM.");
  expect(TALK.English.result.asked("Tuesday, 6 PM")).toBe("You asked for Tuesday, 6 PM.");
});

test("the first screen comes in what you picked, or in the language of your phone", async () => {
  const first = async (cookie: string, language: string) => {
    Object.assign(asked, { cookie, language });
    return Object.values(await firstScreen());
  };
  expect(await first("", "en-IN,hi;q=0.9")).toEqual(["English", false]);
  expect(await first("", "hi-IN,en;q=0.8")).toEqual(["Hindi", false]);
  expect(await first("English", "hi-IN")).toEqual(["English", true]);
  expect(await first("Hindi", "en")).toEqual(["Hindi", true]);
  expect(await first("<script>", "en")).toEqual(["English", false]);
});

test("the screen follows what you speak, until you pick one yourself", () => {
  const { result } = renderHook(() => useScreen("English", false));
  const now = () => [result.current.screen, document.documentElement.lang];
  act(() => result.current.spoken("Tamil"));
  act(() => result.current.spoken(null));
  expect(now()).toEqual(["English", "en"]);
  act(() => result.current.spoken("Hindi"));
  expect(now()).toEqual(["Hindi", "hi"]);
  expect(document.cookie).toBe("");
  act(() => result.current.pick("English"));
  act(() => result.current.spoken("Hindi"));
  expect(now()).toEqual(["English", "en"]);
  expect(document.cookie).toBe("screen=English");

  const picked = renderHook(() => useScreen("English", true)).result;
  act(() => picked.current.spoken("Hindi"));
  expect(picked.current.screen).toBe("English");
});

async function openPage() {
  vi.stubGlobal("matchMedia", () => ({ matches: true, addEventListener() {}, addListener() {} }));
  const fetch = vi.fn(async (path: string, _init?: RequestInit) =>
    Response.json(path === "/api/helpers" ? [SUNITA] : { jobs: [PLAN], notes: [], language: "Hindi" }),
  );
  vi.stubGlobal("fetch", fetch);
  render(<App />);
  await screen.findByRole("button", { name: /^(Call|Change) Sunita$/ });
  return fetch;
}

test("say it in Hindi, and the next screen asks you in Hindi", async () => {
  const fetch = await openPage();
  fireEvent.click(screen.getByRole("button", { name: "Tap and speak" }));
  await screen.findByRole("heading", { name: "सुनीता को फोन करूं?" }, { timeout: 4000 });
  screen.getByText(heard.text);
  expect(fetch.mock.lastCall![0]).toBe("/api/plans");
  expect(fetch.mock.lastCall![1]!.body).toBe(JSON.stringify({ text: heard.text }));
});

test("on the first screen only those who come have a light", async () => {
  await openPage();
  const lights = () => JSON.parse(screen.getByRole("status").textContent!);
  expect(lights()).toEqual({ cook: false, maid: false, driver: false });
  cleanup();
  localStorage.setItem("gharset.board", JSON.stringify({ h1: { day: dayFromToday(1), time: "18:00" } }));
  await openPage();
  expect(lights()).toEqual({ cook: true, maid: false, driver: false });
});

test("one tap turns the whole page into Hindi, and back", async () => {
  await openPage();
  fireEvent.click(screen.getByRole("button", { name: "हिन्दी में दिखाएं" }));
  screen.getByRole("heading", { name: "कल किसे बुलाना है?" });
  screen.getByRole("button", { name: "बुलाएं सुनीता" });
  screen.getByText("डेमो। फोन नहीं बजता।");
  fireEvent.click(screen.getByRole("button", { name: "Show in English" }));
  screen.getByRole("heading", { name: "Who should come tomorrow?" });
});

const booked = (day: string, helper = SUNITA) => task({ status: "confirmed", day, arrive_at: "18:00:00", helper });
const board = (now: ReturnType<typeof task> | null = null) => {
  const { result, rerender } = renderHook((props: { task: typeof now }) => useBoard(props.task), { initialProps: { task: now } });
  return { now: () => result.current, show: (next: typeof now) => rerender({ task: next }) };
};

test("who comes stays in the browser until the day is over", () => {
  vi.useFakeTimers({ now: new Date("2026-12-27T06:00:00Z") });
  const lakshmi = { ...SUNITA, id: "h3", name: "Lakshmi" };
  const first = board();
  first.show(task({ status: "needs_decision", day: "2026-12-28" }));
  expect(first.now()).toEqual({});
  first.show(booked("2026-12-28"));
  first.show(booked("2026-12-27", lakshmi));
  const both = { h1: { day: "2026-12-28", time: "18:00:00" }, h3: { day: "2026-12-27", time: "18:00:00" } };
  expect(first.now()).toEqual(both);
  // The next visit, and the next day.
  expect(board().now()).toEqual(both);
  vi.setSystemTime(new Date("2026-12-28T06:00:00Z"));
  expect(board().now()).toEqual({ h1: both.h1 });
});

test("without storage, or with something odd in it, everything else still works", () => {
  for (const odd of ["{oops", "null", "[1]", '{"h1":null}', '{"h1":{"day":5}}']) {
    localStorage.setItem("gharset.board", odd);
    expect(board().now()).toEqual({});
  }
  const blocked = () => {
    throw new DOMException("no", "SecurityError");
  };
  vi.stubGlobal("localStorage", { getItem: blocked, setItem: blocked });
  expect(Object.keys(board(booked(dayFromToday(1))).now())).toEqual(["h1"]);
});
