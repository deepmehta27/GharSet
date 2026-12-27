import { readFileSync } from "node:fs";

import { cleanup, createEvent, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";

import { Ask } from "@/components/Ask";
import { CheckPlan } from "@/components/CheckPlan";
import { OnCall } from "@/components/OnCall";
import { Result } from "@/components/Result";
import { sceneFor } from "@/lib/scene";
import { LANGUAGES, OWN_NAMES, REQUESTS, sampleReplies } from "@/lib/words";

import { call, calling, PLAN, SUNITA, task, verdict } from "./fakes";

afterEach(cleanup);
const nothing = () => {};
const results = { language: "English", onLanguage: nothing, asked: false, busy: false, onPress: nothing, onStartAgain: nothing };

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
  rerender(<OnCall task={calling({ simulated: false })} {...props} />);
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
  render(<Ask helpers={[SUNITA]} busy={false} onAsk={ask} onHeard={nothing} />);
  const box = screen.getByLabelText("Who should come, and when?");
  fireEvent.change(box, { target: { value: "सुनीता को बुलाओ" } });

  const picking = createEvent.keyDown(box, { key: "Enter", isComposing: true });
  fireEvent(box, picking);
  expect(ask).not.toHaveBeenCalled();

  fireEvent.keyDown(box, { key: "Enter" });
  expect(ask).toHaveBeenCalledWith("सुनीता को बुलाओ", undefined);
});

test("every language has a button, with a request in that language", () => {
  const ask = vi.fn();
  render(<Ask helpers={[SUNITA]} busy={false} onAsk={ask} onHeard={nothing} />);
  const box = screen.getByLabelText<HTMLTextAreaElement>("Who should come, and when?");
  expect(new Set(Object.values(REQUESTS)).size).toBe(10);
  for (const name of LANGUAGES) {
    fireEvent.click(screen.getByRole("button", { name: OWN_NAMES[name] }));
    expect(box.value).toBe(REQUESTS[name]);
    expect(screen.getByRole("listitem").textContent).toContain(name);
    fireEvent.click(screen.getByRole("button", { name: "Make a plan" }));
    expect(ask).toHaveBeenLastCalledWith(REQUESTS[name], name);
  }
  // Tapping it again takes both away.
  fireEvent.click(screen.getByRole("button", { name: OWN_NAMES.Odia }));
  expect(box.value).toBe("");
  expect(screen.getByRole("listitem").textContent).toContain("Marathi");
});

test("picking a language never replaces your own words", () => {
  const ask = vi.fn();
  render(<Ask helpers={[SUNITA]} busy={false} onAsk={ask} onHeard={nothing} />);
  const box = screen.getByLabelText<HTMLTextAreaElement>("Who should come, and when?");
  fireEvent.change(box, { target: { value: "Sunita ko bulao" } });
  fireEvent.click(screen.getByRole("button", { name: OWN_NAMES.Tamil }));
  expect(box.value).toBe("Sunita ko bulao");
  fireEvent.keyDown(box, { key: "Enter" });
  expect(ask).toHaveBeenLastCalledWith("Sunita ko bulao", "Tamil");
  fireEvent.click(screen.getByRole("button", { name: OWN_NAMES.Tamil }));
  expect(box.value).toBe("Sunita ko bulao");
});

test("while we start a call, the button says so", () => {
  const props = { plan: PLAN, helpers: [SUNITA], onApprove: nothing, onStartAgain: nothing };
  const { unmount } = render(<CheckPlan {...props} busy />);
  screen.getByRole("button", { name: "Calling Sunita in Marathi", busy: true });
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
  fireEvent.submit(screen.getByRole("button", { name: /Call Sunita/ }).closest("form")!);
  expect(approve.mock.calls[0][0].occasion).toHaveLength(60);
});

test("you can pick another language, and another helper starts with their own", () => {
  const approve = vi.fn();
  const rekha = { ...SUNITA, id: "h2", name: "Rekha", language: "Hindi", backup_order: 2 };
  render(
    <CheckPlan
      plan={PLAN}
      helpers={[SUNITA, rekha]}
      busy={false}
      onApprove={approve}
      onStartAgain={nothing}
    />,
  );
  const speaks = screen.getByLabelText<HTMLSelectElement>("Speaks");
  expect(speaks.value).toBe("Marathi");
  fireEvent.change(speaks, { target: { value: "Tamil" } });
  fireEvent.click(screen.getByRole("button", { name: "Call Sunita in Tamil" }));
  fireEvent.submit(speaks.form!);
  expect(approve.mock.lastCall![0]).toMatchObject({ helper_id: "h1", language: "Tamil" });

  fireEvent.change(screen.getByLabelText("Who"), { target: { value: "h2" } });
  expect(speaks.value).toBe("Hindi");
  screen.getByRole("button", { name: "Call Rekha in Hindi" });
});

test("the language you picked stays when you still have to choose who to call", () => {
  const approve = vi.fn();
  const plan = { ...PLAN, helper: null, questions: ["Who should I call?"] };
  const props = { plan, helpers: [SUNITA], busy: false, onApprove: approve, onStartAgain: nothing };
  render(<CheckPlan {...props} speaks="Tamil" />);
  fireEvent.change(screen.getByLabelText("Who"), { target: { value: "h1" } });
  fireEvent.submit(screen.getByRole("button", { name: "Call Sunita in Tamil" }).closest("form")!);
  expect(approve.mock.lastCall![0]).toMatchObject({ helper_id: "h1", language: "Tamil" });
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
