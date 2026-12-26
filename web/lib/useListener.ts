"use client";

import { useEffect, useRef, useState } from "react";

import { loadResult, type Task } from "./api";
import { sound } from "./sound";

// If the voice isn't here by then, the words on the screen have to do.
const LONGEST_WAIT_MS = 6000;

/** How sure we are about the language. A better guess is never replaced by a worse one. */
const SURE = { nothing: 0, typed: 1, spoken: 2, picked: 3 };

/**
 * The language the user speaks, for as long as the app is open, and the voice that tells them in it
 * how each call went. It only tells and asks. Calling someone always needs a tap.
 */
export function useListener(task: Task | null, quiet: boolean) {
  const [language, setLanguage] = useState("English");
  const sure = useRef(SURE.nothing);

  function learn(next: string | null, how: keyof typeof SURE) {
    if (!next || SURE[how] < sure.current) return;
    sure.current = SURE[how];
    setLanguage(next);
  }

  const id = task?.id;
  const text = task?.says[language];
  // Two calls can end with the same words, and the second time has to be heard too.
  const version = text ? task?.version : undefined;

  useEffect(() => {
    if (!id || !text || quiet || !sound.ready()) return;
    let over = false;
    const late = setTimeout(() => (over = true), LONGEST_WAIT_MS);
    loadResult(id, language).then(
      (voice) => {
        clearTimeout(late);
        if (!over) void sound.play(voice);
      },
      // The words are on the screen, so a missing voice is not an error.
      () => {},
    );
    return () => {
      over = true;
      clearTimeout(late);
      sound.hush();
    };
  }, [id, text, version, language, quiet]);

  return {
    language,
    typed: (next: string) => learn(next, "typed"),
    spoken: (next: string | null) => learn(next, "spoken"),
    pick: (next: string) => learn(next, "picked"),
  };
}
