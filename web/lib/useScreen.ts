"use client";

import { useEffect, useRef, useState } from "react";

import { type Screen, TALK } from "./talk";

const A_YEAR = 365 * 24 * 60 * 60;

/**
 * The language of the screen. It follows what they speak, until they pick one by hand. That choice
 * is kept in a cookie, so the page already comes in that language next time. See firstScreen.ts.
 */
export function useScreen(first: Screen, picked: boolean) {
  const [screen, setScreen] = useState(first);
  const byHand = useRef(picked);

  useEffect(() => {
    document.documentElement.lang = TALK[screen].lang;
  }, [screen]);

  return {
    screen,
    pick(next: Screen) {
      byHand.current = true;
      setScreen(next);
      document.cookie = `screen=${next}; path=/; max-age=${A_YEAR}; samesite=lax`;
    },
    spoken(language: string | null) {
      if (byHand.current) return;
      if (language === "Hindi" || language === "English") setScreen(language);
    },
  };
}
