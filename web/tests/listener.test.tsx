import { act, cleanup, fireEvent, render, renderHook, screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { Result } from "@/components/Result";
import type { Task } from "@/lib/api";
import { sound } from "@/lib/sound";
import { useFlow } from "@/lib/useFlow";
import { useListener } from "@/lib/useListener";
import { LANGUAGES, OWN_NAMES } from "@/lib/words";

import { calling, declined, fakeBackend, later } from "./fakes";

const SAYS = { Hindi: "क्या मैं रेखा को फोन करूं?", Tamil: "ஃபோன் பண்ணட்டுமா?", English: "Should I?" };
const asking = (changes: Partial<Task> = {}): Task => ({
  ...declined(),
  headline: "Sunita can't come. Call Rekha, your backup?",
  says: SAYS,
  ...changes,
});

/** Every voice that was asked for, and a way to answer. */
let asked: string[];
let answer: () => unknown;
/** `asked` in every single render, because one wrong moment is enough to open the microphone. */
let waited: boolean[];
const played = () =>
  vi.mocked(sound.play).mock.calls.map(([voice]) => new TextDecoder().decode(voice));

beforeEach(() => {
  vi.useFakeTimers();
  asked = [];
  waited = [];
  answer = () => undefined;
  vi.stubGlobal("fetch", async (path: string, init: RequestInit) => {
    const { language } = JSON.parse(String(init.body));
    asked.push(`${path} ${language}`);
    return (await answer()) ?? new Response(language);
  });
  vi.spyOn(sound, "ready").mockReturnValue(true);
  vi.spyOn(sound, "hush").mockImplementation(() => {});
  vi.spyOn(sound, "play").mockResolvedValue();
});
afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

const pass = (ms = 0) => act(() => vi.advanceTimersByTimeAsync(ms));

async function listen(task: Task | null = null, quiet = false) {
  const hook = (props: { task: Task | null; quiet: boolean }) => {
    const listener = useListener(props.task, props.quiet, "English");
    waited.push(listener.asked);
    return listener;
  };
  const { result, rerender } = renderHook(hook, { initialProps: { task, quiet } });
  await pass();
  return {
    listener: () => result.current,
    show: async (next: Task | null, quiet = false) => {
      rerender({ task: next, quiet });
      await pass();
    },
  };
}

test("the result is told once, in the language they spoke", async () => {
  const { listener, show } = await listen();
  act(() => listener().spoken("Tamil"));
  await show(calling());
  expect(asked).toEqual([]);
  await show(asking());
  await show(asking());
  expect(asked).toEqual(["/api/tasks/t1/voice Tamil"]);
  expect(played()).toEqual(["Tamil"]);
});

test("we only wait for an answer once we finished asking, and the echo is gone", async () => {
  const voice = later<void>();
  vi.mocked(sound.play).mockReturnValueOnce(voice.wait());
  const { listener, show } = await listen(asking());
  await pass(1000);
  expect(listener().asked).toBe(false);
  voice.finish();
  await pass(200);
  expect(listener().asked).toBe(false);
  await pass(100);
  expect(listener().asked).toBe(true);
  // With the sound off, nobody listens either. With it on again, we tell it again first.
  await show(asking(), true);
  expect(listener().asked).toBe(false);
  const again = later<void>();
  vi.mocked(sound.play).mockReturnValueOnce(again.wait());
  await show(asking());
  await pass(1000);
  expect(listener().asked).toBe(false);
  // They turn it off while we talk, which also ends the voice.
  await show(asking(), true);
  again.finish();
  await pass(1000);
  vi.mocked(sound.play).mockReturnValueOnce(later<void>().wait());
  waited = [];
  await show(asking());
  await pass(1000);
  expect(waited).not.toContain(true);
});

test("in another language we ask again first", async () => {
  const { listener } = await listen(asking());
  await pass(300);
  const voice = later<void>();
  vi.mocked(sound.play).mockReturnValueOnce(voice.wait());
  const seen: boolean[] = [];
  await act(async () => {
    listener().pick("Tamil");
  });
  seen.push(listener().asked);
  await pass(1000);
  seen.push(listener().asked);
  voice.finish();
  await pass(300);
  expect([...seen, listener().asked]).toEqual([false, false, true]);
});

test("without a voice, or after they moved on, nobody waits for an answer", async () => {
  answer = () => Response.json({ error: "Voice is used up for today." }, { status: 429 });
  const { listener, show } = await listen(asking());
  await pass(1000);
  expect(listener().asked).toBe(false);
  answer = () => undefined;
  await show(asking({ version: 9 }));
  await show(calling());
  await pass(1000);
  expect(listener().asked).toBe(false);
});

test("two calls that end the same way are both told", async () => {
  const { show } = await listen(asking());
  await show(calling());
  await show(asking({ version: 5 }));
  expect(played()).toEqual(["English", "English"]);
});

test("a language they picked beats what we heard, and that beats what they typed", async () => {
  const { listener } = await listen();
  const after = (step: () => void) => {
    act(step);
    return listener().language;
  };
  expect(after(() => listener().typed("Hindi"))).toBe("Hindi");
  expect(after(() => listener().spoken("Tamil"))).toBe("Tamil");
  expect(after(() => listener().typed("Hindi"))).toBe("Tamil");
  expect(after(() => listener().spoken(null))).toBe("Tamil");
  expect(after(() => listener().pick("Odia"))).toBe("Odia");
  expect(after(() => listener().spoken("Tamil"))).toBe("Odia");
});

test("with the sound off nothing is loaded, and turning it on tells them", async () => {
  const { show } = await listen(asking(), true);
  expect(asked).toEqual([]);
  await show(asking());
  expect(played()).toEqual(["English"]);
});

test("a voice that comes after they moved on is never played", async () => {
  const voice = later<Response>();
  answer = voice.wait;
  const { show } = await listen(asking());
  await show(calling());
  voice.finish(new Response("late"));
  await pass();
  expect([asked.length, played()]).toEqual([1, []]);
});

test("a voice that takes too long, or fails, is left out", async () => {
  const voice = later<Response>();
  answer = voice.wait;
  const { show } = await listen(asking());
  await pass(6100);
  voice.finish(new Response("late"));
  await pass();
  answer = () => Response.json({ error: "Voice is used up for today." }, { status: 429 });
  await show(asking({ version: 9 }));
  expect([asked.length, played()]).toEqual([2, []]);
});

test("moving on ends the voice", async () => {
  const { show } = await listen(asking());
  vi.mocked(sound.hush).mockClear();
  await show(null);
  expect(sound.hush).toHaveBeenCalled();
});

test("a tap on a button ends the voice right away", async () => {
  const answered = later<Task>();
  const backend = fakeBackend({ "/helpers": [], "/tasks/t1/actions call_backup": answered.wait });
  vi.stubGlobal("fetch", backend.fetch);
  const { result } = renderHook(() => useFlow());
  act(() => result.current.open(null, asking()));
  vi.mocked(sound.hush).mockClear();
  await act(async () => void result.current.press("call_backup"));
  expect(sound.hush).toHaveBeenCalled();
  answered.finish(calling());
  await pass();
});

const show = (language: string, task = asking()) => {
  const props = { asked: false, busy: false, onPress: vi.fn(), onStartAgain: vi.fn(), onLanguage: vi.fn() };
  render(<Result task={task} language={language} {...props} />);
  return { ...props, big: screen.getByRole("heading", { level: 1 }).textContent };
};

test("their language is big, and English stays under it", () => {
  expect(show("Hindi").big).toBe(SAYS.Hindi);
  expect(screen.getByText("Sunita can't come. Call Rekha, your backup?")).toBeTruthy();
});

test("in English the screen is as it was", () => {
  expect(show("English").big).toBe("Sunita can't come. Call Rekha, your backup?");
  expect(screen.queryByText(SAYS.English)).toBeNull();
});

test("they can change the language, and that never calls anyone", () => {
  const { onLanguage, onPress } = show("Hindi");
  fireEvent.change(screen.getByLabelText("Hear this in"), { target: { value: "Tamil" } });
  expect(onLanguage).toHaveBeenCalledWith("Tamil");
  expect(onPress).not.toHaveBeenCalled();
});

test("after stop there is nothing to tell", () => {
  expect(show("Hindi", asking({ says: {}, headline: "Stopped." })).big).toBe("Stopped.");
  expect(screen.queryByLabelText("Hear this in")).toBeNull();
});

test("every language we call in can be chosen by its own name", () => {
  expect(Object.keys(OWN_NAMES)).toEqual([...LANGUAGES, "English"]);
});
