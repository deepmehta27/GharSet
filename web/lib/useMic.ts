"use client";

import { useEffect, useRef, useState } from "react";

import { sound } from "./sound";
import { followSpeech, TICK_MS } from "./speech";

// Long enough for one sentence, and half of what the backend allows.
const LONGEST_MS = 15_000;
// If it opened by itself and nobody says anything, it closes again and sends nothing.
const NOBODY_TALKS_MS = 8000;
// Chrome and Firefox record the first one, older iPhones the second.
const KINDS = ["audio/webm;codecs=opus", "audio/mp4"];

// They said no to the browser's question. Only a tap on "Speak" may ask again.
export const visit = { refused: false };

export type MicState = "off" | "asking" | "listening" | "writing";

/**
 * Records until you stop talking, has it written down, then hands over what was heard. A second tap
 * ends it too, for noisy rooms and browsers that can't tell how loud it is.
 *
 * `cancel` turns the microphone off at any moment and drops what was said. Every recording has a
 * number, so one that was dropped can't come back later.
 */
export function useMic<Heard>(
  hear: (recording: Blob) => Promise<Heard>,
  use: (heard: Heard) => void,
) {
  const [state, setState] = useState<MicState>("off");
  const [error, setError] = useState("");
  // Only known in the browser, so the button appears after the first render.
  const [possible, setPossible] = useState(false);
  const recorder = useRef<MediaRecorder | null>(null);
  const current = useRef(0);
  const latest = useRef({ hear, use });
  latest.current = { hear, use };

  useEffect(() => {
    setPossible(typeof MediaRecorder !== "undefined" && !!navigator.mediaDevices?.getUserMedia);
    // They left this screen.
    return drop;
  }, []);

  function drop() {
    current.current++;
    if (recorder.current?.state === "recording") recorder.current.stop();
  }

  function cancel() {
    drop();
    setState("off");
  }

  async function start(byItself = false) {
    const mine = ++current.current;
    const dropped = () => current.current !== mine;
    const fail = (message: string) => {
      if (dropped()) return;
      setState("off");
      setError(message);
    };
    sound.hush();
    setError("");
    setState("asking");
    let stream: MediaStream;
    const closed = sound.forMicrophone();
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      visit.refused = false;
    } catch {
      closed();
      visit.refused = true;
      // If it opened by itself they never asked for it, so a no is not an error.
      return fail(
        byItself
          ? ""
          : "I can't use your microphone. Allow it in your browser, or type it instead.",
      );
    }
    const letGo = () => {
      stream.getTracks().forEach((track) => track.stop());
      closed();
    };
    if (dropped()) return letGo();

    let recording: MediaRecorder;
    try {
      const mimeType = KINDS.find((kind) => MediaRecorder.isTypeSupported(kind));
      recording = new MediaRecorder(stream, { mimeType, audioBitsPerSecond: 32_000 });
      recording.start();
    } catch {
      letGo();
      return fail("Your browser can't record right now. Please type it instead.");
    }
    const parts: Blob[] = [];
    const timer = setTimeout(() => recording.stop(), LONGEST_MS);
    const loudness = sound.meter(stream);
    const follow = followSpeech();
    const opened = Date.now();
    const listening = setInterval(() => {
      const speech = loudness ? follow(loudness()) : "talking";
      if (speech === "done") recording.stop();
      if (speech === "waiting" && byItself && Date.now() - opened > NOBODY_TALKS_MS) {
        cancel();
        setError("I didn't hear anything. Tap Speak to try again, or type it.");
      }
    }, TICK_MS);
    recording.ondataavailable = (event) => parts.push(event.data);
    recording.onstop = async () => {
      clearTimeout(timer);
      clearInterval(listening);
      letGo();
      if (dropped()) return;
      setState("writing");
      try {
        const heard = await latest.current.hear(new Blob(parts, { type: recording.mimeType }));
        // They may have stopped the call or answered in another way while we were writing.
        if (dropped()) return;
        setState("off");
        latest.current.use(heard);
      } catch (problem) {
        fail((problem as Error).message);
      }
    };
    recorder.current = recording;
    setState("listening");
  }

  /** Without a tap. Only if we can tell when they stop talking, or it would just keep going. */
  function open() {
    if (state === "off" && possible && !visit.refused && sound.ready()) void start(true);
  }

  function tap() {
    sound.unlock();
    if (state === "off") void start();
    else if (state === "listening") recorder.current?.stop();
  }

  return { state, error, possible, open, tap, cancel };
}
