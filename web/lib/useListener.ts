"use client";

import { useEffect, useRef, useState } from "react";

import { loadResult, type Task } from "./api";
import { sound } from "./sound";

// If the voice isn't here by then, the words on the screen have to do.
const LONGEST_WAIT_MS = 6000;
// Our question can end with "OK". Let it fade out before the microphone opens.
const ECHO_MS = 300;

/** How sure we are about the language. A better guess is never replaced by a worse one. */
const SURE = { nothing: 0, typed: 1, spoken: 2, picked: 3 };

/**
 * The language the user speaks, for as long as the app is open, and the voice that tells them in it
 * how each call went. It only tells and asks. What they answer is up to Result.tsx.
 *
 * `asked` is true once we finished telling this result in this language. Then they can answer.
 */
export function useListener(task: Task | null, quiet: boolean, screen: string) {
  const [heard, setHeard] = useState<string>();
  // Until we know better, it is the language of the screen.
  const language = heard ?? screen;
  const [told, setTold] = useState("");
  const sure = useRef(SURE.nothing);

  function learn(next: string | null, how: keyof typeof SURE) {
    if (!next || SURE[how] < sure.current) return;
    sure.current = SURE[how];
    setHeard(next);
  }

  const id = task?.id;
  const text = task?.says[language];
  // Two calls can end with the same words, and the second time has to be heard too.
  const version = text ? task?.version : undefined;
  const result = `${id} ${version} ${language}`;

  useEffect(() => {
    if (!id || !text || quiet || !sound.ready()) return;
    setTold("");
    let over = false;
    const late = setTimeout(() => (over = true), LONGEST_WAIT_MS);
    loadResult(id, language).then(
      async (voice) => {
        clearTimeout(late);
        if (over) return;
        await sound.play(voice);
        await new Promise((resolve) => setTimeout(resolve, ECHO_MS));
        if (!over) setTold(result);
      },
      // The words are on the screen, so a missing voice is not an error.
      () => {},
    );
    return () => {
      over = true;
      clearTimeout(late);
      sound.hush();
    };
  }, [id, text, version, language, quiet, result]);

  return {
    language,
    asked: !quiet && !!text && told === result,
    typed: (next: string) => learn(next, "typed"),
    spoken: (next: string | null) => learn(next, "spoken"),
    pick: (next: string) => learn(next, "picked"),
  };
}
