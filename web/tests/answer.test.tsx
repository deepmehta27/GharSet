import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { Result } from "@/components/Result";
import { hearAnswer, type Task } from "@/lib/api";

import { call, SUNITA, task, verdict } from "./fakes";

// The microphone has its own tests. This one hears something as soon as we call `says`.
const mic = vi.hoisted(() => ({
  state: "off",
  open: vi.fn(),
  tap: vi.fn(),
  cancel: vi.fn(),
  hear: (_: Blob): Promise<unknown> => Promise.resolve(),
  use: (_: { text: string; yes: boolean }) => {},
}));
vi.mock("@/lib/useMic", () => ({
  useMic: (hear: typeof mic.hear, use: typeof mic.use) => {
    Object.assign(mic, { hear, use });
    return { ...mic, error: "", possible: true };
  },
}));

const offered = (changes: Partial<Task> = {}) =>
  task({
    version: 3,
    status: "needs_decision",
    headline: "Sunita can come at 7 PM.",
    options: [
      { action: "accept_offer", label: "OK, at 7 PM" },
      { action: "stop", label: "Stop here" },
    ],
    can_say_yes: true,
    calls: [call({ ended_at: "x", reply: "7 baje", verdict: verdict("counter_offer") })],
    says: { Hindi: "क्या यह ठीक है?", Tamil: "இது சரியா இருக்குமா?" },
    ...changes,
  });

function open(changes: Partial<Task> = {}, asked = true) {
  const props = {
    task: offered(changes),
    language: "Hindi",
    busy: false,
    onLanguage: vi.fn(),
    onPress: vi.fn(),
    onStartAgain: vi.fn(),
    onBack: vi.fn(),
  };
  const { rerender } = render(<Result {...props} asked={asked} />);
  const show = (next: { asked?: boolean; language?: string; busy?: boolean }) =>
    rerender(<Result {...props} asked={asked} {...next} />);
  return { ...props, show };
}
const says = (text: string, yes: boolean) => act(async () => mic.use({ text, yes }));

beforeEach(() => {
  mic.state = "off";
  vi.clearAllMocks();
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

test("after we asked, the microphone opens once, and a yes presses the first button", async () => {
  const { onPress, show } = open({}, false);
  expect(mic.open).not.toHaveBeenCalled();
  show({ asked: true });
  show({ asked: true });
  expect(mic.open).toHaveBeenCalledOnce();
  await says("हां चलेगा", true);
  expect(onPress.mock.calls).toEqual([["accept_offer"]]);
});

test("anything else books nobody, and we say what we heard", async () => {
  const { onPress, show } = open();
  await says("नहीं", false);
  expect(onPress).not.toHaveBeenCalled();
  expect(screen.getByRole("alert").textContent).toContain("I heard “नहीं”, so I didn't book anything.");
  // It doesn't open again by itself.
  expect(mic.open).toHaveBeenCalledOnce();
  mic.state = "listening";
  show({});
  expect(screen.queryByRole("alert")).toBeNull();
});

test("a yes can also start the next call, and anything else calls nobody", async () => {
  const { onPress } = open({
    yes_calls: true,
    options: [
      { action: "call_again", label: "Call Sunita once more" },
      { action: "call_backup", label: "Call Rekha" },
      { action: "stop", label: "Stop here" },
    ],
  });
  expect(mic.open).toHaveBeenCalledOnce();
  expect(screen.getByRole("button", { name: "Stop here" })).toBeTruthy();
  await says("nahi", false);
  expect(onPress).not.toHaveBeenCalled();
  expect(screen.getByRole("alert").textContent).toContain("so I didn't call anyone.");
  await says("haan", true);
  expect(onPress.mock.calls).toEqual([["call_again"]]);
});

test("where only a tap counts, there is no microphone at all", () => {
  open({ can_say_yes: false, options: [{ action: "call_backup", label: "Call Rekha" }] });
  expect(mic.open).not.toHaveBeenCalled();
  expect(screen.queryByRole("button", { name: "Speak" })).toBeNull();
  expect(screen.queryByText(/just say yes/)).toBeNull();
});

test.each(["OK, at 7\u00a0PM", "No, leave it", "Back to everyone"])(
  "a tap on “%s” turns the microphone off, and it stays off",
  (name) => {
    const { show } = open({}, false);
    fireEvent.click(screen.getByRole("button", { name }));
    expect(mic.cancel).toHaveBeenCalledOnce();
    show({ asked: true });
    expect(mic.open).not.toHaveBeenCalled();
  },
);

test("in another language we stop listening, ask again, and then listen again", () => {
  const { show, onLanguage } = open();
  fireEvent.change(screen.getByLabelText("Hear this in"), { target: { value: "Tamil" } });
  expect(mic.cancel).toHaveBeenCalledOnce();
  expect(onLanguage).toHaveBeenCalledWith("Tamil");
  show({ language: "Tamil", asked: false });
  expect(mic.open).toHaveBeenCalledOnce();
  show({ language: "Tamil", asked: true });
  expect(mic.open).toHaveBeenCalledTimes(2);
});

test("what they say goes to the backend with this task, and changes nothing by itself", async () => {
  const fetch = vi.fn(async (..._: unknown[]) => Response.json({ text: "haan", yes: true }));
  vi.stubGlobal("fetch", fetch);
  const recording = new Blob(["sound"], { type: "audio/webm" });
  expect(await hearAnswer(task({ helper: SUNITA }), recording)).toEqual({ text: "haan", yes: true });
  expect(fetch.mock.calls).toEqual([
    ["/api/tasks/t1/listen", expect.objectContaining({ method: "POST", body: recording })],
  ]);
});
