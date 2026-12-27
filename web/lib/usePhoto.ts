"use client";

import { useEffect, useRef, useState } from "react";

import { type PhotoList, readPhoto } from "./api";
import { shrink } from "./photo";

/**
 * Reads a photo of a handwritten list, then hands over the text. The photo stays on the screen, so
 * the user can compare the two.
 *
 * Every photo has a number, so the answer about one that was dropped can't come back later.
 */
export function usePhoto(use: (read: PhotoList) => void) {
  const [reading, setReading] = useState(false);
  const [error, setError] = useState("");
  const [picture, setPicture] = useState("");
  const [doubts, setDoubts] = useState<string[]>([]);
  const current = useRef(0);
  const latest = useRef(use);
  latest.current = use;

  useEffect(() => () => void current.current++, []);
  useEffect(() => () => URL.revokeObjectURL(picture), [picture]);

  /** Forget the photo and what it said. */
  function drop() {
    current.current++;
    setReading(false);
    setError("");
    setPicture("");
    setDoubts([]);
  }

  /** `load` gives us the photo: the one they took, or our sample. */
  async function read(load: () => Blob | Promise<Blob>) {
    drop();
    const mine = current.current;
    const dropped = () => current.current !== mine;
    setReading(true);
    try {
      const photo = await shrink(await load());
      if (dropped()) return;
      setPicture(URL.createObjectURL(photo));
      const list = await readPhoto(photo);
      if (dropped()) return;
      setDoubts(list.doubts);
      latest.current(list);
    } catch (problem) {
      if (!dropped()) setError((problem as Error).message);
    }
    if (!dropped()) setReading(false);
  }

  return { reading, error, picture, doubts, read, drop };
}
