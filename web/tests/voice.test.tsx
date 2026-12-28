import { act, cleanup, fireEvent, render, renderHook, screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { Ask } from "@/components/Ask";
import { OnCall } from "@/components/OnCall";
import { sound } from "@/lib/sound";
import { followSpeech, TICK_MS } from "@/lib/speech";
import { useFlow } from "@/lib/useFlow";
import { useMic, visit } from "@/lib/useMic";

import { call, calling, declined, DETAILS, fakeBackend, later, problem, SUNITA, task } from "./fakes";

const QUESTION = "/tasks/t1/calls/c1/voice question";
const REPLY = "/tasks/t1/calls/c1/voice reply";
const SIMULATE = "/tasks/t1/calls/c1/simulate";
const mp3 = (name: string) => () => new Response(name);
const played = () =>
  vi.mocked(sound.play).mock.calls.map(([voice]) => new TextDecoder().decode(voice));

/** `voice` requests are told apart by the line they ask for. */
async function start(routes: Record<string, unknown>) {
  const backend = fakeBackend({
    "/helpers": [SUNITA],
    "/tasks": task(),
    "/tasks/t1/actions call": calling(),
    [QUESTION]: mp3("question"),
    [REPLY]: mp3("reply"),
    ...routes,
  });
  vi.stubGlobal("fetch", backend.fetch);
  const { result } = renderHook(() => useFlow());
  const flow = () => result.current;
  await act(() => vi.advanceTimersByTimeAsync(0));
  return { backend, flow };
}
const pass = (ms = 0) => act(() => vi.advanceTimersByTimeAsync(ms));

beforeEach(() => {
  visit.refused = false;
  vi.useFakeTimers();
  vi.spyOn(sound, "ready").mockReturnValue(true);
  vi.spyOn(sound, "ring").mockImplementation(() => {});
  vi.spyOn(sound, "hush").mockImplementation(() => {});
  vi.spyOn(sound, "play").mockResolvedValue();
});
afterEach(() => {
  cleanup();
  sound.mute(false);
  vi.useRealTimers();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

test("it rings, then we hear the caller", async () => {
  const { flow } = await start({});
  await act(() => flow().approve(DETAILS));
  expect(sound.ring).toHaveBeenCalledOnce();
  await pass(1400);
  expect([flow().moment, played()]).toEqual(["ringing", []]);
  await pass(200);
  expect([flow().moment, played()]).toEqual(["talking", ["question"]]);
});

test("a slow voice doesn't hold up the call", async () => {
  const { flow } = await start({ [QUESTION]: later().wait });
  await act(() => flow().approve(DETAILS));
  await pass(5000);
  expect(flow().moment).toBe("ringing");
  await pass(1100);
  expect([flow().moment, played()]).toEqual(["talking", []]);
});

test("without a voice the call goes on in silence", async () => {
  const { flow } = await start({ [QUESTION]: problem(429, "Voice is used up for today.") });
  await act(() => flow().approve(DETAILS));
  await pass(2300);
  expect([flow().moment, flow().error, played()]).toEqual(["talking", "", []]);
});

test("with the sound off, nothing is loaded or paid for", async () => {
  const { backend, flow } = await start({});
  act(() => flow().toggleSound());
  await act(() => flow().approve(DETAILS));
  await pass(2300);
  expect(flow().moment).toBe("talking");
  expect(sound.ring).not.toHaveBeenCalled();
  expect(backend.sent).not.toContain(QUESTION);
});

test("we hear the scripted answer before we see the verdict", async () => {
  const speaking = later<void>();
  const { flow } = await start({ [SIMULATE]: declined() });
  await act(() => flow().approve(DETAILS));
  await pass(2300);
  vi.mocked(sound.play).mockReturnValue(speaking.wait());
  act(() => void flow().answer({ result: "connected" }));
  await pass();
  expect(flow().saying?.reply).toBe("Nahi");
  expect(flow().task?.status).toBe("calling");
  speaking.finish();
  await pass();
  expect(flow().saying).toBeNull();
  expect(flow().task?.status).toBe("awaiting_backup_approval");
  expect(played()).toEqual(["question", "reply"]);
});

test("a slow voice doesn't hold back the verdict", async () => {
  const { flow } = await start({ [SIMULATE]: declined(), [REPLY]: later().wait });
  await act(() => flow().approve(DETAILS));
  await pass(2300);
  act(() => void flow().answer({ result: "connected" }));
  await pass(5900);
  expect(flow().task?.status).toBe("calling");
  await pass(200);
  expect(flow().task?.status).toBe("awaiting_backup_approval");
  expect(played()).toEqual(["question"]);
});

test("your own reply is not read back to you", async () => {
  const { backend, flow } = await start({ [SIMULATE]: declined() });
  await act(() => flow().approve(DETAILS));
  await pass(2300);
  await act(() => flow().answer({ reply: "Nahi" }));
  expect(flow().task?.status).toBe("awaiting_backup_approval");
  expect(backend.sent).not.toContain(REPLY);
});

test("starting over during the answer doesn't bring the old task back", async () => {
  const speaking = later<void>();
  const { flow } = await start({
    [SIMULATE]: declined(),
    "/tasks/t1": declined(),
    "/tasks/t1/actions stop": declined(),
  });
  await act(() => flow().approve(DETAILS));
  await pass(2300);
  vi.mocked(sound.play).mockReturnValue(speaking.wait());
  act(() => void flow().answer({ result: "connected" }));
  await pass();
  act(() => flow().startAgain());
  speaking.finish();
  await pass();
  expect([flow().task, flow().saying]).toEqual([null, null]);
});

/** A microphone that hands over one recording when it is stopped. */
function fakeMicrophone(allowed = true, records = true) {
  const track = { stop: vi.fn() };
  class Recorder {
    static isTypeSupported = (kind: string) => kind === "audio/mp4";
    state = "inactive";
    mimeType: string;
    ondataavailable = (_: { data: Blob }) => {};
    onstop = () => {};
    constructor(_: unknown, options: { mimeType: string }) {
      this.mimeType = options.mimeType;
    }
    start() {
      if (!records) throw new DOMException("no", "NotSupportedError");
      this.state = "recording";
    }
    stop() {
      this.state = "inactive";
      this.ondataavailable({ data: new Blob(["sound"]) });
      this.onstop();
    }
  }
  vi.stubGlobal("MediaRecorder", Recorder);
  const getUserMedia = async () => {
    if (!allowed) throw new DOMException("no", "NotAllowedError");
    return { getTracks: () => [track] };
  };
  vi.stubGlobal("navigator", { mediaDevices: { getUserMedia } });
  return track;
}

test("what you said is sent, and the microphone is turned off", async () => {
  const track = fakeMicrophone();
  const hear = vi.fn(async (_: Blob) => "Haan");
  const use = vi.fn();
  const { result } = renderHook(() => useMic(hear, use));
  act(() => result.current.tap());
  await pass();
  expect(result.current.state).toBe("listening");
  act(() => result.current.tap());
  await pass();
  expect(hear.mock.calls[0][0].type).toBe("audio/mp4");
  expect(use).toHaveBeenCalledWith("Haan");
  expect(track.stop).toHaveBeenCalled();
  expect(result.current.state).toBe("off");
});

test("an iPhone is told when we play and when we listen", async () => {
  const audioSession = { type: "auto" };
  fakeMicrophone();
  Object.assign(navigator, { audioSession });
  sound.unlock();
  expect(audioSession.type).toBe("playback");
  const { result, unmount } = renderHook(() => useMic(async () => "Haan", vi.fn()));
  act(() => result.current.tap());
  await pass();
  // Any tap unlocks the sound. While we listen, that must not turn off the microphone.
  sound.unlock();
  expect([result.current.state, audioSession.type]).toEqual(["listening", "play-and-record"]);
  act(() => result.current.tap());
  await pass();
  expect(audioSession.type).toBe("playback");
  act(() => result.current.tap());
  await pass();
  unmount();
  expect(audioSession.type).toBe("playback");
  fakeMicrophone(false);
  Object.assign(navigator, { audioSession });
  const refused = renderHook(() => useMic(async () => "Haan", vi.fn())).result;
  act(() => refused.current.tap());
  await pass();
  expect(audioSession.type).toBe("playback");
});

test("with our sound off, an iPhone leaves your music alone", async () => {
  const audioSession = { type: "auto" };
  fakeMicrophone();
  Object.assign(navigator, { audioSession });
  const { result } = renderHook(() => useFlow());
  act(() => result.current.toggleSound());
  expect(audioSession.type).toBe("auto");
  // Every tap unlocks the sound, also with ours off.
  sound.unlock();
  expect(audioSession.type).toBe("auto");
  // The microphone still works, and after it their music comes back.
  const closed = sound.forMicrophone();
  expect(audioSession.type).toBe("play-and-record");
  closed();
  expect(audioSession.type).toBe("auto");
  act(() => result.current.toggleSound());
  expect(audioSession.type).toBe("playback");
});

test("turning the sound off stops a voice in the middle, and tells the phone at once", () => {
  const audioSession = { type: "playback" };
  vi.stubGlobal("navigator", { audioSession });
  const stop = vi.spyOn(sound, "hush");
  sound.mute(true);
  expect([stop.mock.calls.length, audioSession.type]).toEqual([1, "auto"]);
});

test("it stops listening by itself", async () => {
  const track = fakeMicrophone();
  const { result } = renderHook(() => useMic(async () => "Haan", vi.fn()));
  act(() => result.current.tap());
  await pass(15_100);
  expect(track.stop).toHaveBeenCalled();
  expect(result.current.state).toBe("off");
});

test("leaving while you speak turns the microphone off and sends nothing", async () => {
  const track = fakeMicrophone();
  const hear = vi.fn(async () => "Haan");
  const { result, unmount } = renderHook(() => useMic(hear, vi.fn()));
  act(() => result.current.tap());
  await pass();
  unmount();
  expect(track.stop).toHaveBeenCalled();
  expect(hear).not.toHaveBeenCalled();
});

test("stopping the call while we write means the reply is never used", async () => {
  fakeMicrophone();
  const writing = later<string>();
  const use = vi.fn();
  const { result, unmount } = renderHook(() => useMic(writing.wait, use));
  act(() => result.current.tap());
  await pass();
  act(() => result.current.tap());
  await pass();
  unmount();
  writing.finish("Haan");
  await pass();
  expect(use).not.toHaveBeenCalled();
});

test("if the browser can't record, the microphone is turned off and you can type", async () => {
  const track = fakeMicrophone(true, false);
  const { result } = renderHook(() => useMic(vi.fn(), vi.fn()));
  act(() => result.current.tap());
  await pass();
  expect(track.stop).toHaveBeenCalled();
  expect(result.current.state).toBe("off");
  expect(result.current.error).toContain("type it instead");
});

test("allowing the microphone after you answered doesn't turn it on", async () => {
  const track = fakeMicrophone();
  const { result } = renderHook(() => useMic(vi.fn(), vi.fn()));
  act(() => {
    result.current.tap();
    result.current.cancel();
  });
  await pass();
  expect(track.stop).toHaveBeenCalled();
  expect(result.current.state).toBe("off");
});

test.each(["Play the scripted answer", "Don't pick up", "Ho ho", "Stop the call"])(
  "%s turns the microphone off and drops the recording",
  async (button) => {
    const track = fakeMicrophone();
    const fetch = vi.fn();
    vi.stubGlobal("fetch", fetch);
    render(
      <OnCall
        task={calling()}
        moment="talking"
        yourTurn={false}
        saying={null}
        busy={false}
        onAnswer={vi.fn()}
        onStop={vi.fn()}
      />,
    );
    fireEvent.click(screen.getByRole("button", { name: "Speak" }));
    await pass();
    expect(track.stop).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: button }));
    await pass();
    expect(track.stop).toHaveBeenCalled();
    expect(fetch).not.toHaveBeenCalled();
    expect(screen.getByRole("button", { name: "Speak" })).toBeTruthy();
  },
);

/** The first screen, with a microphone that hears `texts` one after the other. */
function askWith(...texts: string[]) {
  const track = fakeMicrophone();
  vi.stubGlobal("fetch", async () => Response.json({ text: texts.shift(), language: "Tamil" }));
  const onAsk = vi.fn();
  const onHeard = vi.fn();
  const props = { helpers: [], board: {}, onAsk, onHeard, onPick: vi.fn() };
  const { rerender } = render(<Ask {...props} busy={false} />);
  const find = () => screen.getByRole<HTMLTextAreaElement>("textbox");
  const box = { get value() { return find().value; } };
  const type = (value: string) => fireEvent.change(find(), { target: { value } });
  const tap = async (name: string) => {
    fireEvent.click(screen.getByRole("button", { name }));
    await pass();
  };
  const busy = (now: boolean) => rerender(<Ask {...props} busy={now} />);
  return { track, onAsk, onHeard, box, type, tap, busy };
}

test("one tap and one sentence: speaking goes straight to the plan", async () => {
  const { tap, onAsk, onHeard, busy, box } = askWith("Sunita kal 6 baje aaye");
  expect(screen.queryByRole("textbox")).toBeNull();
  await tap("Tap and speak");
  expect(onAsk).not.toHaveBeenCalled();
  await tap("Listening. Just talk");
  expect(onHeard).toHaveBeenCalledWith("Tamil");
  expect(onAsk.mock.calls).toEqual([["Sunita kal 6 baje aaye", undefined]]);
  busy(true);
  screen.getByText("“Sunita kal 6 baje aaye”");
  expect(screen.getByRole<HTMLButtonElement>("button", { name: "Making a plan" }).disabled).toBe(true);
  // It didn't work. Their words are still there, to change or to send again.
  busy(false);
  expect(box.value).toBe("Sunita kal 6 baje aaye");
  await tap("Make a plan");
  expect(onAsk).toHaveBeenCalledTimes(2);
});

test("speaking never replaces what you typed, and doesn't send it either", async () => {
  const { box, type, tap, onHeard, onAsk } = askWith("6 baje");
  await tap("Type");
  await tap("Speak");
  type("Sunita ko bulao");
  await tap("Listening. Just talk");
  expect(box.value).toBe("Sunita ko bulao 6 baje");
  expect(onHeard).toHaveBeenCalledWith("Tamil");
  expect(onAsk).not.toHaveBeenCalled();
});

test("in the box, speaking again replaces what you said before", async () => {
  const { box, tap, onAsk } = askWith("Sunita 6 baje", "Sunita 7 baje");
  await tap("Type");
  for (const _ of [1, 2]) {
    await tap("Speak");
    await tap("Listening. Just talk");
  }
  expect(box.value).toBe("Sunita 7 baje");
  expect(onAsk).not.toHaveBeenCalled();
});

test("clearing the box brings the big microphone back", async () => {
  const { type, tap } = askWith();
  await tap("Type");
  type("Sunita");
  await tap("Clear it");
  expect(screen.queryByRole("textbox")).toBeNull();
  screen.getByRole("button", { name: "Tap and speak" });
});

test("picking a sample request turns the microphone off", async () => {
  const { track, onAsk, tap } = askWith();
  await tap("Tap and speak");
  await tap("Kal 4 log dinner pe hain, Sunita ko bol do 6 baje aaye");
  expect(track.stop).toHaveBeenCalled();
  expect(onAsk).toHaveBeenCalledOnce();
});

test("without permission you can still type", async () => {
  fakeMicrophone(false);
  render(
    <OnCall
      task={calling()}
      moment="talking"
      yourTurn={false}
      saying={null}
      busy={false}
      onAnswer={vi.fn()}
      onStop={vi.fn()}
    />,
  );
  fireEvent.click(screen.getByRole("button", { name: "Speak" }));
  await pass();
  expect(screen.getByRole("alert").textContent).toContain("type it instead");
  expect(screen.getByRole<HTMLInputElement>("textbox").disabled).toBe(false);
});

test("while the helper speaks, you see their words", () => {
  const saying = call({ reply: "नाही हो", reply_en: "No" });
  render(
    <OnCall task={calling()} moment="talking" yourTurn={false} saying={saying} busy onAnswer={vi.fn()} onStop={vi.fn()} />,
  );
  expect(screen.getByLabelText("नाही हो")).toBeTruthy();
  expect(screen.queryByRole("textbox")).toBeNull();
});

/** What it makes of a room, tick by tick. `[0.2, 1000]` is a loudness of 0.2 for a second. */
function follow(...parts: [number, number][]) {
  const step = followSpeech();
  const seen = parts.map(([loudness, ms]) => {
    let last = "";
    // Speech goes up and down, a room doesn't.
    for (let tick = 0; tick < ms / TICK_MS; tick++) {
      last = step(loudness > 0.05 && tick % 5 === 4 ? loudness / 8 : loudness);
    }
    return last;
  });
  return seen;
}

test("it notices when you stop talking, but not when you only pause", () => {
  expect(follow([0.002, 500], [0.2, 800], [0.002, 1000], [0.2, 800], [0.002, 1600])).toEqual([
    "waiting",
    "talking",
    "talking",
    "talking",
    "done",
  ]);
});

test("a click or a humming fan is not someone talking", () => {
  expect(follow([0.002, 500], [0.2, 100], [0.002, 3000])).toEqual(["waiting", "waiting", "waiting"]);
  // Clicks at different speeds, for five seconds.
  for (const gap of [150, 300, 600]) {
    const clicks = Array.from({ length: 5000 / (gap + 50) }, () => [[0.2, 50], [0.002, gap]]);
    expect(follow([0.002, 500], ...(clicks.flat() as [number, number][])).at(-1)).toBe("waiting");
  }
  expect(follow([0.04, 4000])).toEqual(["waiting"]);
  expect(follow([0.04, 1000], [0.3, 1000], [0.04, 1600])).toEqual(["waiting", "talking", "done"]);
});

test("a short haan is enough", () => {
  expect(follow([0.002, 500], [0.2, 250], [0.002, 1600])).toEqual(["waiting", "talking", "done"]);
});

/** A call in which the microphone hears `loudness`, which can change on the way. */
async function onCall(room: { loudness: number }, allowed = true) {
  const track = fakeMicrophone(allowed);
  vi.spyOn(sound, "unlock").mockImplementation(() => {});
  vi.spyOn(sound, "meter").mockReturnValue(() => room.loudness);
  const listen = vi.fn(async () => Response.json({ text: "Haan, dekhti hoon" }));
  vi.stubGlobal("fetch", listen);
  const onAnswer = vi.fn();
  const show = (yourTurn: boolean, moment: "talking" | "thinking" = "talking") => (
    <OnCall
      task={calling()}
      moment={moment}
      yourTurn={yourTurn}
      saying={null}
      busy={moment === "thinking"}
      onAnswer={onAnswer}
      onStop={vi.fn()}
    />
  );
  const { rerender } = render(show(false));
  await pass();
  const type = (value: string) =>
    fireEvent.change(screen.getByRole("textbox"), { target: { value } });
  return { track, listen, onAnswer, type, turn: (...now: Parameters<typeof show>) => rerender(show(...now)) };
}

test("after the question you just talk, without a single tap", async () => {
  const room = { loudness: 0.002 };
  const { track, onAnswer, turn } = await onCall(room);
  expect(screen.getByRole("button", { name: "Speak" })).toBeTruthy();
  turn(true);
  await pass(500);
  expect(screen.getByRole("button", { name: "Listening. Just talk" })).toBeTruthy();
  room.loudness = 0.2;
  await pass(1000);
  room.loudness = 0.002;
  await pass(1600);
  expect(track.stop).toHaveBeenCalled();
  expect(onAnswer).toHaveBeenCalledExactlyOnceWith({ reply: "Haan, dekhti hoon" });
  turn(false, "thinking");
  expect(screen.getByText("Haan, dekhti hoon")).toBeTruthy();
  expect(screen.getByRole("status").textContent).toContain("real yes");
});

test("typing closes the microphone, so a TV can't answer for you", async () => {
  const room = { loudness: 0.002 };
  const { track, listen, onAnswer, type, turn } = await onCall(room);
  turn(true);
  await pass(500);
  room.loudness = 0.2;
  await pass(500);
  type("N");
  expect(track.stop).toHaveBeenCalled();
  room.loudness = 0.002;
  await pass(3000);
  expect(screen.getByRole<HTMLInputElement>("textbox").value).toBe("N");
  expect([listen.mock.calls.length, onAnswer.mock.calls.length]).toEqual([0, 0]);
});

test("typing while your voice is written down keeps what you type", async () => {
  const room = { loudness: 0.002 };
  const { listen, onAnswer, type, turn } = await onCall(room);
  const writing = later<Response>();
  listen.mockImplementation(writing.wait);
  turn(true);
  await pass(500);
  room.loudness = 0.2;
  await pass(1000);
  room.loudness = 0.002;
  await pass(1600);
  expect(screen.getByRole("button", { name: "Writing it down" })).toBeTruthy();
  type("Nahi");
  writing.finish(Response.json({ text: "Haan" }));
  await pass();
  expect(screen.getByRole<HTMLInputElement>("textbox").value).toBe("Nahi");
  expect(onAnswer).not.toHaveBeenCalled();
});

test("if you type during the question, the microphone never opens by itself", async () => {
  const { type, turn } = await onCall({ loudness: 0.002 });
  type("Nahi");
  turn(true);
  await pass(100);
  expect(screen.getByRole("button", { name: "Speak" })).toBeTruthy();
});

test("a no to the microphone is not an error, and it only asks again after a tap", async () => {
  const { turn } = await onCall({ loudness: 0.002 }, false);
  const asked = vi.spyOn(navigator.mediaDevices, "getUserMedia");
  turn(true);
  await pass(100);
  expect(asked).toHaveBeenCalledOnce();
  expect(screen.queryByRole("alert")).toBeNull();

  // The next call in the same visit.
  cleanup();
  const next = await onCall({ loudness: 0.002 }, false);
  const askedAgain = vi.spyOn(navigator.mediaDevices, "getUserMedia");
  next.turn(true);
  await pass(100);
  expect(askedAgain).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole("button", { name: "Speak" }));
  await pass();
  expect(askedAgain).toHaveBeenCalledOnce();
  expect(screen.getByRole("alert").textContent).toContain("type it instead");
});

test("if nobody talks, it closes and sends nothing", async () => {
  const { track, listen, onAnswer, turn } = await onCall({ loudness: 0.002 });
  turn(true);
  await pass(8200);
  expect(track.stop).toHaveBeenCalled();
  expect(screen.getByRole("alert").textContent).toContain("didn't hear anything");
  expect([listen.mock.calls.length, onAnswer.mock.calls.length]).toEqual([0, 0]);
  // And it doesn't open again by itself.
  turn(false);
  turn(true);
  await pass(100);
  expect(screen.getByRole("button", { name: "Speak" })).toBeTruthy();
});

test("it doesn't open after you stopped the call or picked an answer", async () => {
  const { track, turn } = await onCall({ loudness: 0.002 });
  fireEvent.click(screen.getByRole("button", { name: "Stop the call" }));
  turn(true);
  await pass(100);
  expect(screen.getByRole("button", { name: "Speak" })).toBeTruthy();
  expect(track.stop).not.toHaveBeenCalled();
});

test("it is your turn only after the question was heard, and never with the sound off", async () => {
  const speaking = later<void>();
  vi.mocked(sound.play).mockReturnValue(speaking.wait());
  const { flow } = await start({});
  await act(() => flow().approve(DETAILS));
  await pass(2300);
  expect([flow().moment, flow().yourTurn]).toEqual(["talking", false]);
  speaking.finish();
  await pass();
  expect(flow().yourTurn).toBe(true);
  act(() => flow().toggleSound());
  expect(flow().yourTurn).toBe(false);
});
