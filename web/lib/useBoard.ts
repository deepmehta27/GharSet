"use client";

import { useEffect, useRef, useState } from "react";

import type { Task } from "./api";
import { dayFromToday } from "./words";

/** When a helper comes. They really said yes to it. */
export interface Booking {
  day: string;
  time: string;
}
/** The next booking of each helper, by their id. */
export type Board = Record<string, Booking>;

const KEY = "gharset.board";

const upcoming = (board: Board): Board => {
  const today = dayFromToday(0);
  return Object.fromEntries(Object.entries(board).filter(([, { day }]) => day >= today));
};

/**
 * The board after a call. A yes adds a booking. It takes away the one of anybody who was asked for
 * this visit first, and a plain no takes away a booking for that very day and time.
 */
export function after(board: Board, task: Task): Board {
  const next = { ...board };
  for (const { helper, verdict } of task.calls) {
    const booking = next[helper.id];
    if (booking?.day !== task.day) continue;
    const replaced = task.status === "confirmed" && helper.id !== task.helper.id;
    if (replaced || (verdict?.outcome === "declined" && booking.time === task.arrive_at)) {
      delete next[helper.id];
    }
  }
  if (task.status === "confirmed") next[task.helper.id] = { day: task.day, time: task.arrive_at };
  return next;
}

function read(): Board {
  try {
    return upcoming(JSON.parse(localStorage.getItem(KEY) ?? "{}"));
  } catch {
    // Storage is off, or something else wrote there.
    return {};
  }
}

/**
 * Who comes when. It stays in this browser until the day is over, so you can look in the evening
 * who comes tomorrow. Nothing of it is sent to us.
 */
export function useBoard(task: Task | null): Board {
  const [board, setBoard] = useState<Board>({});
  const latest = useRef<Board>({});

  function keep(next: Board) {
    latest.current = next;
    setBoard(next);
  }

  // Only the browser knows it, so it appears after the first render.
  useEffect(() => keep(read()), []);

  useEffect(() => {
    if (!task) return;
    const next = after(latest.current, task);
    if (JSON.stringify(next) === JSON.stringify(latest.current)) return;
    keep(upcoming(next));
    try {
      localStorage.setItem(KEY, JSON.stringify(latest.current));
    } catch {
      // Then we only know it until the page is closed.
    }
  }, [task]);

  return board;
}
