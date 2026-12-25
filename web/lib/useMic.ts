"use client";

import { useEffect, useRef, useState } from "react";

import { sound } from "./sound";

/** The backend counts every recording as this long. */
const LONGEST_MS = 15_000;
// Chrome and Firefox record the first one, older iPhones the second.
const KINDS = ["audio/webm;codecs=opus", "audio/mp4"];

export type MicState = "off" | "asking" | "listening" | "writing";

/** Records until the second tap, has it written down, then hands over the text. */
export function useMic(hear: (recording: Blob) => Promise<string>, use: (text: string) => void) {
  const [state, setState] = useState<MicState>("off");
  const [error, setError] = useState("");
  // Only known in the browser, so the button appears after the first render.
  const [possible, setPossible] = useState(false);
  const recorder = useRef<MediaRecorder | null>(null);
  const here = useRef(true);
  const latest = useRef({ hear, use });
  latest.current = { hear, use };

  useEffect(() => {
    here.current = true;
    setPossible(typeof MediaRecorder !== "undefined" && !!navigator.mediaDevices?.getUserMedia);
    return () => {
      // They left this screen. Turn the microphone off and send nothing.
      here.current = false;
      if (recorder.current?.state === "recording") recorder.current.stop();
    };
  }, []);

  async function start() {
    sound.hush();
    setError("");
    setState("asking");
    let stream: MediaStream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    } catch {
      if (!here.current) return;
      setState("off");
      setError("I can't use your microphone. Allow it in your browser, or type it instead.");
      return;
    }
    const letGo = () => stream.getTracks().forEach((track) => track.stop());
    if (!here.current) return letGo();

    const mimeType = KINDS.find((kind) => MediaRecorder.isTypeSupported(kind));
    const recording = new MediaRecorder(stream, { mimeType, audioBitsPerSecond: 32_000 });
    const parts: Blob[] = [];
    const timer = setTimeout(() => recording.stop(), LONGEST_MS);
    recording.ondataavailable = (event) => parts.push(event.data);
    recording.onstop = async () => {
      clearTimeout(timer);
      letGo();
      if (!here.current) return;
      setState("writing");
      try {
        const text = await latest.current.hear(new Blob(parts, { type: recording.mimeType }));
        // They may have stopped the call while we were writing.
        if (here.current) latest.current.use(text);
      } catch (problem) {
        if (here.current) setError((problem as Error).message);
      } finally {
        if (here.current) setState("off");
      }
    };
    recorder.current = recording;
    recording.start();
    setState("listening");
  }

  function tap() {
    if (state === "off") void start();
    else if (state === "listening") recorder.current?.stop();
  }

  return { state, error, possible, tap };
}
