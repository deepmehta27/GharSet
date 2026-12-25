import { act, cleanup, fireEvent, render, renderHook, screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { OnCall } from "@/components/OnCall";
import { sound } from "@/lib/sound";
import { useFlow } from "@/lib/useFlow";
import { useMic } from "@/lib/useMic";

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
  vi.useFakeTimers();
  vi.spyOn(sound, "ready").mockReturnValue(true);
  vi.spyOn(sound, "ring").mockImplementation(() => {});
  vi.spyOn(sound, "hush").mockImplementation(() => {});
  vi.spyOn(sound, "play").mockResolvedValue();
});
afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

test("it rings, then we hear the caller", async () => {
  const { flow } = await start({});
  await act(() => flow().approve(DETAILS));
  expect(sound.ring).toHaveBeenCalledOnce();
  await pass(2000);
  expect([flow().moment, played()]).toEqual(["ringing", []]);
  await pass(300);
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
function fakeMicrophone(allowed = true) {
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

test("without permission you can still type", async () => {
  fakeMicrophone(false);
  render(
    <OnCall
      task={calling()}
      moment="talking"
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
    <OnCall task={calling()} moment="talking" saying={saying} busy onAnswer={vi.fn()} onStop={vi.fn()} />,
  );
  expect(screen.getByLabelText("नाही हो")).toBeTruthy();
  expect(screen.queryByRole("textbox")).toBeNull();
});
