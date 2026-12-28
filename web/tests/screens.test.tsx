import { readFileSync } from "node:fs";

import { cleanup, createEvent, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";

import { Ask } from "@/components/Ask";
import { CheckPlan } from "@/components/CheckPlan";
import { OnCall } from "@/components/OnCall";
import { RealCall } from "@/components/RealCall";
import { Result } from "@/components/Result";
import { sceneFor } from "@/lib/scene";
import type { Plan } from "@/lib/api";
import { TALK, TalkProvider } from "@/lib/talk";
import { after } from "@/lib/useBoard";
import { dayFromToday, LANGUAGES, OWN_NAMES, REQUESTS, sampleReplies } from "@/lib/words";

import { call, calling, PLAN, SUNITA, task, verdict } from "./fakes";

afterEach(cleanup);
const nothing = () => {};
const results = { language: "English", onLanguage: nothing, asked: false, busy: false, onPress: nothing, onStartAgain: nothing };

const first = { helpers: [SUNITA], board: {}, busy: false, onAsk: nothing, onPick: nothing, onHeard: nothing };
const REKHA = { ...SUNITA, id: "h2", name: "Rekha", language: "Hindi", backup_order: 2 };
const radio = (name: string) => screen.getByRole<HTMLInputElement>("radio", { name });

const SEVEN = verdict("counter_offer", [
  ["Clear yes", true, "Prism: 95% confirmed"],
  ["No contradiction", true, "Prism: 3% chance the reply contradicts itself"],
  ["Same day and time", false, "Asked for 6 PM, they said 7 PM"],
]);

test("an accepted offer doesn't show a red no", () => {
  const done = task({ status: "confirmed", options: [], calls: [call({ verdict: SEVEN })] });
  render(<Result {...results} task={done} />);
  expect(screen.getByText("A yes you both agreed on")).toBeTruthy();
  expect(screen.getByText("Asked for 6 PM, they said 7 PM, and you agreed")).toBeTruthy();
  expect(screen.queryByText("No")).toBeNull();
});

test("a yes without a time shows that you agreed to it", () => {
  const noTime = verdict("unclear", [["Same day and time", false, "They didn't say a time"]]);
  const calls = [call({ verdict: noTime })];
  const { rerender } = render(<Result {...results} task={task({ status: "needs_decision", calls })} />);
  expect(screen.getByText("Not a yes yet")).toBeTruthy();
  rerender(<Result {...results} task={task({ status: "confirmed", options: [], calls })} />);
  expect(screen.getByText("A yes you both agreed on")).toBeTruthy();
  expect(screen.getByText("They didn't say a time, and you agreed")).toBeTruthy();
});

test("a time never breaks over two lines", () => {
  render(<Result {...results} task={task({ headline: "Dinner sorted. Rekha, 6 PM, confirmed." })} />);
  expect(screen.getByRole("heading", { level: 1 }).textContent).toContain("6\u00a0PM");
});

test("before you accept it, the other time is shown as it is", () => {
  const open = task({ status: "needs_decision", calls: [call({ verdict: SEVEN })] });
  render(<Result {...results} task={open} />);
  expect(screen.getByText("Yes, but not then")).toBeTruthy();
  expect(screen.getByText("No")).toBeTruthy();
});

test("only a simulated call is called simulated", () => {
  const props = { moment: "ringing", yourTurn: false, saying: null, busy: false, onAnswer: nothing, onStop: nothing } as const;
  const { rerender } = render(<OnCall task={calling()} {...props} />);
  expect(screen.getByText("Simulated call")).toBeTruthy();
  rerender(<RealCall task={calling({ simulated: false })} onStop={nothing} />);
  expect(screen.getByText("Real phone call. In Marathi")).toBeTruthy();
  expect(screen.queryByText("Simulated call")).toBeNull();
});

test("the call can be stopped while the reply is judged", () => {
  const stop = vi.fn();
  render(<OnCall task={calling()} moment="thinking" yourTurn={false} saying={null} busy onAnswer={nothing} onStop={stop} />);
  fireEvent.click(screen.getByRole("button", { name: "Stop the call" }));
  expect(stop).toHaveBeenCalledOnce();
});

test("Enter sends the request, but not while picking a suggested word", () => {
  const ask = vi.fn();
  render(<Ask {...first} onAsk={ask} />);
  const box = screen.getByLabelText("Who should come, and when?");
  fireEvent.change(box, { target: { value: "सुनीता को बुलाओ" } });

  const picking = createEvent.keyDown(box, { key: "Enter", isComposing: true });
  fireEvent(box, picking);
  expect(ask).not.toHaveBeenCalled();

  fireEvent.keyDown(box, { key: "Enter" });
  expect(ask).toHaveBeenCalledWith("सुनीता को बुलाओ", undefined);
});

test("every language has a button that tries a request in it", () => {
  const ask = vi.fn();
  render(<Ask {...first} onAsk={ask} />);
  expect(new Set(Object.values(REQUESTS)).size).toBe(10);
  for (const name of LANGUAGES) {
    fireEvent.click(screen.getByRole("button", { name: OWN_NAMES[name] }));
    expect(ask).toHaveBeenLastCalledWith(REQUESTS[name], name);
  }
});

test("everyone of the home is one tap away, the backup last, with who already said yes", () => {
  const pick = vi.fn();
  const maid = { ...SUNITA, id: "h3", name: "Lakshmi", role: "maid", language: "Kannada" };
  const board = { h3: { day: dayFromToday(1), time: "16:00:00" } };
  render(<Ask {...first} helpers={[SUNITA, REKHA, maid]} board={board} onPick={pick} />);
  const people = () =>
    within(screen.getByRole("list", { name: "Your helpers" })).getAllByRole("listitem");
  const rows = people().map((row) => row.textContent!.replace(/\u00a0/g, " "));
  expect(rows).toEqual([
    "SunitaCook, speaks MarathiCall",
    "LakshmiMaid, speaks KannadaConfirmed, tomorrow, 4 PMChange",
    "RekhaCook, speaks HindiIf Sunita can't comeCall",
  ]);
  const sure = people().map((row) => !!row.querySelector("[data-sure]"));
  expect(sure).toEqual([false, true, false]);
  fireEvent.click(screen.getByRole("button", { name: "Change Lakshmi" }));
  expect(pick).toHaveBeenCalledExactlyOnceWith(maid);
});

test("a visit whose time is over is not coming soon", () => {
  vi.useFakeTimers({ now: new Date("2026-12-27T20:30:00+05:30"), toFake: ["Date"] });
  const at = (time: string) => ({ h1: { day: "2026-12-27", time } });
  const soon = () => screen.queryByRole("region", { name: "Coming soon" });
  const { rerender } = render(<Ask {...first} board={at("08:00:00")} />);
  expect(soon()).toBeNull();
  rerender(<Ask {...first} board={at("21:00:00")} />);
  expect(soon()).toBeTruthy();
  vi.useRealTimers();
});

test("who comes today or tomorrow is at the top, the soonest first", () => {
  vi.useFakeTimers({ now: new Date("2026-12-27T12:00:00+05:30"), toFake: ["Date"] });
  const board = {
    h1: { day: dayFromToday(1), time: "18:00:00" },
    h2: { day: dayFromToday(0), time: "20:00:00" },
  };
  const { rerender } = render(<Ask {...first} helpers={[SUNITA, REKHA]} board={board} />);
  const soon = () => screen.queryByRole("region", { name: "Coming soon" });
  const rows = within(soon()!).getAllByRole("listitem");
  expect(rows.map((row) => row.textContent!.replace(/\u00a0/g, " "))).toEqual([
    "RekhaToday, 8 PM",
    "SunitaTomorrow, 6 PM",
  ]);
  // Further off, it is only next to their name.
  rerender(<Ask {...first} board={{ h1: { day: dayFromToday(3), time: "18:00:00" } }} />);
  expect(soon()).toBeNull();
  vi.useRealTimers();
});

test("someone who was replaced, or said no to that time, is no longer coming", () => {
  const six = { day: "2026-12-26", time: "18:00:00" };
  const no = verdict("declined", []);
  const asked = [call({ verdict: no }), call({ id: "c2", helper: REKHA })];
  // Sunita had said yes to 6. Asked for 7 she said no, and Rekha said yes.
  const seven = { day: six.day, time: "19:00:00" };
  const replaced = task({ status: "confirmed", helper: REKHA, arrive_at: seven.time, calls: asked });
  expect(after({ h1: six }, replaced)).toEqual({ h2: seven });
  // A no to another time says nothing about the one she agreed to.
  const open = { status: "awaiting_backup_approval" as const, calls: [call({ verdict: no })] };
  expect(after({ h1: six }, task({ ...open, arrive_at: seven.time }))).toEqual({ h1: six });
  expect(after({ h1: six }, task(open))).toEqual({});
  // Another day stays as it is.
  const later = { day: "2026-12-28", time: "18:00:00" };
  expect(after({ h1: later }, replaced)).toEqual({ h1: later, h2: seven });
});

test("a Hindi screen says what the reply means in Hindi, if we have it", () => {
  const shown = (changes: Parameters<typeof call>[0], screenLanguage: "English" | "Hindi") => {
    const calls = [call({ reply: "हो, बघते", reply_en: "Yes, I'll see.", ...changes })];
    const { container, unmount } = render(
      <TalkProvider value={TALK[screenLanguage]}>
        <Result {...results} task={task({ status: "needs_decision", calls })} />
      </TalkProvider>,
    );
    const meaning = container.querySelector(".meaning");
    const found = meaning && [meaning.getAttribute("lang"), meaning.textContent];
    unmount();
    return found;
  };
  const both = { reply_hi: "हां, देखना पड़ेगा।" };
  expect(shown(both, "Hindi")).toEqual(["hi", "हां, देखना पड़ेगा।"]);
  expect(shown(both, "English")).toEqual(["en", "Yes, I'll see."]);
  expect(shown({}, "Hindi")).toEqual(["en", "Yes, I'll see."]);
  // They spoke Hindi, so there is nothing to explain.
  expect(shown({ reply_hi: "हो, बघते" }, "Hindi")).toBeNull();
});

test("while we translate, the verdict is there and says that more is coming", () => {
  const said = call({ reply: "Udya nahi", verdict: verdict("declined"), meaning_due: true });
  const shown = (changes: Parameters<typeof call>[0]) => (
    <Result {...results} task={task({ calls: [{ ...said, ...changes }] })} />
  );
  const { rerender } = render(shown({}));
  expect(screen.getByRole("status").textContent).toBe("Translating");
  screen.getByRole("heading", { level: 2 });
  rerender(shown({ reply_en: "Not tomorrow", translated: true, meaning_due: false }));
  screen.getByText("Not tomorrow");
  expect(screen.queryByText("Translating")).toBeNull();
  // It didn't work, so we don't promise anything.
  rerender(shown({ meaning_due: false }));
  expect(screen.queryByText("Translating")).toBeNull();
});

test("they can choose the language before they read how it went", () => {
  const says = { English: "Sunita can't come.", Hindi: "Sunita नहीं आ सकतीं।" };
  const { container } = render(<Result {...results} task={task({ says, calls: [call()] })} />);
  const order = [...container.querySelectorAll(".tell, .verdict")].map((part) => part.className);
  expect(order).toEqual(["tell", "card verdict"]);
});

test("while we start a call, the button says so", () => {
  const props = { plan: PLAN, helpers: [SUNITA], onApprove: nothing, onStartAgain: nothing };
  const { unmount } = render(<CheckPlan {...props} busy />);
  screen.getByRole("button", { name: "Calling Sunita", busy: true });
  unmount();
  const options = [
    { action: "call_backup" as const, label: "Call Rekha" },
    { action: "stop" as const, label: "Stop here" },
  ];
  const { rerender } = render(<Result {...results} task={task({ options })} />);
  fireEvent.click(screen.getByRole("button", { name: "Call Rekha" }));
  rerender(<Result {...results} busy task={task({ options })} />);
  screen.getByRole("button", { name: "Calling Rekha", busy: true });
  screen.getByRole("button", { name: "Stop here", busy: false });
  // It didn't work, so they can try again.
  rerender(<Result {...results} task={task({ options })} />);
  screen.getByRole("button", { name: "Call Rekha", busy: false });
});

test("a very long occasion from the model doesn't block approval", () => {
  const approve = vi.fn();
  const plan = { ...PLAN, occasion: "x".repeat(200) };
  render(
    <CheckPlan plan={plan} helpers={[SUNITA]} busy={false} onApprove={approve} onStartAgain={nothing} />,
  );
  fireEvent.submit(screen.getByRole("button", { name: "Yes, call Sunita" }).closest("form")!);
  expect(approve.mock.calls[0][0].occasion).toHaveLength(60);
});

test("you can pick another language, and another helper starts with their own", () => {
  const approve = vi.fn();
  render(
    <CheckPlan
      plan={PLAN}
      helpers={[SUNITA, REKHA]}
      busy={false}
      onApprove={approve}
      onStartAgain={nothing}
    />,
  );
  // First only the question. Everything else is one tap away.
  expect(screen.queryByRole("radio")).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "Change" }));
  const speaks = screen.getByLabelText<HTMLSelectElement>("Speaks");
  expect(speaks.value).toBe("Marathi");
  fireEvent.change(speaks, { target: { value: "Tamil" } });
  screen.getByText("Cook, speaks Tamil");
  fireEvent.submit(speaks.form!);
  expect(approve.mock.lastCall![0]).toMatchObject({ helper_id: "h1", language: "Tamil" });

  fireEvent.click(radio("Rekha"));
  expect(speaks.value).toBe("Hindi");
  screen.getByRole("button", { name: "Yes, call Rekha" });
});

test("the language you picked stays when you still have to choose who to call", () => {
  const approve = vi.fn();
  const plan = { ...PLAN, helper: null, questions: ["Who should I call?"] };
  const props = { plan, helpers: [SUNITA], busy: false, onApprove: approve, onStartAgain: nothing };
  render(<CheckPlan {...props} speaks="Tamil" />);
  expect(screen.getByRole("heading", { level: 1 }).textContent).toBe("Who should I call?");
  expect(screen.queryByRole("button", { name: /call Sunita/ })).toBeNull();
  // Enter sends a form too, even without a button.
  fireEvent.submit(document.querySelector("form")!);
  expect(approve).not.toHaveBeenCalled();
  fireEvent.click(radio("Sunita"));
  fireEvent.submit(screen.getByRole("button", { name: "Yes, call Sunita" }).closest("form")!);
  expect(approve.mock.lastCall![0]).toMatchObject({ helper_id: "h1", language: "Tamil" });
});

/** A plan from the backend, with only the answers it still needs. */
function openPlan(changes: Partial<Plan>) {
  const approve = vi.fn();
  const plan = { ...PLAN, day: dayFromToday(1), ...changes };
  render(
    <CheckPlan plan={plan} helpers={[SUNITA]} busy={false} onApprove={approve} onStartAgain={nothing} />,
  );
  const title = () => screen.getByRole("heading", { level: 1 }).textContent;
  const call = () => screen.getByRole<HTMLButtonElement>("button", { name: "Yes, call Sunita" });
  const times = () =>
    screen.getAllByRole<HTMLInputElement>("radio").flatMap(({ name, value }) => (name === "time" ? [value] : []));
  return { approve, title, call, times };
}

test("only the missing time is asked, and one tap answers it", () => {
  const questions = ["What time should they come?"];
  const { approve, title, call } = openPlan({ arrive_at: null, questions });
  expect([title(), call().disabled]).toEqual(["What time should Sunita come?", true]);
  // The headline asks it already.
  expect(screen.queryByText(questions[0])).toBeNull();
  expect(screen.queryByLabelText("Speaks")).toBeNull();
  expect(screen.queryByRole("radio", { name: "Sunita" })).toBeNull();
  fireEvent.click(radio("5 PM"));
  expect([title(), call().disabled]).toEqual(["Shall I call Sunita?", false]);
  // The answer can still be changed.
  fireEvent.change(screen.getByLabelText("Another time"), { target: { value: "17:15" } });
  fireEvent.click(call());
  expect(approve.mock.lastCall![0]).toMatchObject({ day: dayFromToday(1), arrive_at: "17:15" });
  expect(radio("5:15 PM").checked).toBe(true);
});

test("“morning or evening?” has exactly two answers", () => {
  const question = "Is 6 in the morning or the evening?";
  const { times } = openPlan({ arrive_at: null, questions: [question] });
  screen.getByText(question);
  expect(times()).toEqual(["06:00", "18:00"]);
  cleanup();
  const noon = openPlan({ arrive_at: null, questions: ["Is 12 in the morning or the evening?"] });
  expect(noon.times()).toEqual(["00:00", "12:00"]);
});

test("a time that is over today can't be tapped", () => {
  vi.useFakeTimers({ now: new Date("2026-12-27T10:35:00Z") });
  try {
    const { times } = openPlan({ day: "2026-12-27", arrive_at: null, questions: ["What time should they come?"] });
    // It is 4:05 PM in India.
    expect(times()).toEqual(["17:00", "18:00", "19:00", "20:00"]);
    fireEvent.click(radio("Tomorrow"));
    expect(times()).toContain("07:00");
  } finally {
    vi.useRealTimers();
  }
});

test("“that time has passed” is said, with other days and times to tap", () => {
  const question = "That time has already passed. When should they come?";
  const { times } = openPlan({ questions: [question] });
  screen.getByText(question);
  expect(times().length).toBeGreaterThan(3);
});

test("we offer exactly the languages the backend can call in", () => {
  const backend = readFileSync("../backend/app/household.py", "utf8");
  const known = [...backend.matchAll(/^ {4}[A-Z]+ = "(\w+)"$/gm)].map((match) => match[1]);
  expect(known).toHaveLength(10);
  expect(LANGUAGES).toEqual(known);
});

test("all answers to try are in the helper's language, with the times of the plan", () => {
  const answers = LANGUAGES.map((language) => sampleReplies("18:30:00", language));
  expect(new Set(answers.flat()).size).toBe(LANGUAGES.length * 3);
  for (const [, , other] of answers) expect(other).toMatch(/^6:30.+7:30/);
  expect(answers[0]).toEqual(["Haan, dekhti hoon", "Haan haan", "6:30 nahi, 7:30 baje aaungi"]);
});

test("the house matches the checks", () => {
  const scene = (answer: ReturnType<typeof verdict>) => {
    const { floor, walls, roof } = sceneFor(
      task({ status: "needs_decision", calls: [call({ verdict: answer })] }),
      "ringing",
    );
    return [floor, walls, roof];
  };
  const noTime = verdict("unclear", [
    ["Clear yes", true, ""],
    ["No contradiction", true, ""],
    ["Same day and time", false, ""],
  ]);
  const vague = verdict("unclear", [
    ["Clear yes", false, ""],
    ["No contradiction", true, ""],
  ]);
  expect(scene(noTime)).toEqual(["set", "set", "loose"]);
  expect(scene(vague)).toEqual(["set", "loose", "loose"]);
  expect(scene(SEVEN)).toEqual(["set", "set", "aside"]);
  expect(scene(verdict("declined"))).toEqual(["fallen", "fallen", "fallen"]);
});
