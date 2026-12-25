"use client";

import { useEffect, useRef, useState } from "react";

import {
  type Action,
  createTask,
  getHelpers,
  type Helper,
  makePlan,
  type Plan,
  playHelper,
  pressButton,
  readTask,
  type Task,
  type TaskDetails,
} from "./api";
import type { CallMoment } from "./scene";

const RINGING_MS = 2200;
const LOOK_AGAIN_MS = 2000;
const LOOKS = 75;

const canStop = (task: Task) => task.options.some((option) => option.action === "stop");
const wait = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

/** Stop a task, even if it moved on since we last looked. */
async function stopTask(task: Task): Promise<Task> {
  try {
    return await pressButton(task, "stop");
  } catch {
    const now = await readTask(task.id);
    return canStop(now) ? pressButton(now, "stop") : now;
  }
}

/** The backend may still be judging this reply. Look again until it has an answer. */
async function judged(task: Task, callId: string, gone: () => boolean): Promise<Task> {
  for (let look = 0; look < LOOKS && !gone(); look++) {
    const call = task.calls.find((item) => item.id === callId);
    if (!call || call.ended_at || call.reply === null) break;
    await wait(LOOK_AGAIN_MS);
    task = await readTask(task.id);
  }
  return task;
}

/**
 * Everything that happens between "what do you need" and "sorted".
 *
 * Every step belongs to one visit. "Start over" begins a new visit, so an answer that comes in
 * late can't bring the old task back, and a call that was about to start is stopped.
 */
export function useFlow() {
  const [helpers, setHelpers] = useState<Helper[]>([]);
  const [plan, setPlan] = useState<Plan | null>(null);
  const [task, setTask] = useState<Task | null>(null);
  const [moment, setMoment] = useState<CallMoment>("ringing");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const visit = useRef(0);

  const callId = task?.status === "calling" ? task.calls.at(-1)?.id : undefined;

  useEffect(() => {
    // If this fails, we load them again together with the plan.
    getHelpers().then(setHelpers, () => {});
  }, []);

  // Let the phone ring for a moment before they pick up.
  useEffect(() => {
    if (!callId) return;
    setMoment("ringing");
    const timer = setTimeout(
      () => setMoment((now) => (now === "ringing" ? "talking" : now)),
      RINGING_MS,
    );
    return () => clearTimeout(timer);
  }, [callId]);

  async function run(work: (gone: () => boolean) => Promise<void>) {
    if (busy) return;
    const mine = visit.current;
    const gone = () => visit.current !== mine;
    setBusy(true);
    setError("");
    try {
      await work(gone);
    } catch (problem) {
      if (!gone()) setError((problem as Error).message);
    } finally {
      if (!gone()) setBusy(false);
    }
  }

  /** Never go back to an older version of the same task. */
  const show = (next: Task) =>
    setTask((now) => (now?.id === next.id && now.version > next.version ? now : next));

  async function abandon(old: Task) {
    if (!canStop(old)) return;
    try {
      await stopTask(old);
    } catch {
      setError(`I couldn't stop the call to ${old.helper.name}. Please check your internet.`);
    }
  }

  const ask = (text: string) =>
    run(async (gone) => {
      const [next, list] = await Promise.all([
        makePlan(text),
        helpers.length ? helpers : getHelpers(),
      ]);
      if (gone()) return;
      setHelpers(list);
      setPlan(next);
    });

  const approve = (details: TaskDetails) =>
    run(async (gone) => {
      const created = await createTask(details);
      if (gone()) return abandon(created);
      const calling = await pressButton(created, "call");
      if (gone()) return abandon(calling);
      show(calling);
    });

  const press = (action: Action) =>
    run(async (gone) => {
      if (!task) return;
      try {
        const next = await pressButton(task, action);
        if (gone()) return abandon(next);
        show(next);
      } catch (problem) {
        // Maybe it moved on in another tab. Show what is true now.
        const now = await readTask(task.id);
        if (gone()) return abandon(now);
        show(now);
        throw problem;
      }
    });

  const answer = (reply: { reply?: string; result?: string }) =>
    run(async (gone) => {
      const call = task?.calls.at(-1);
      if (!task || !call) return;
      setMoment("thinking");
      let problem = new Error("That took too long. Please try again.");
      try {
        const next = await playHelper(task, call, reply).catch((reason: Error) => {
          problem = reason;
          return readTask(task.id);
        });
        const now = await judged(next, call.id, gone);
        if (gone()) return;
        show(now);
        if (now.calls.find((item) => item.id === call.id)?.ended_at) return;
      } catch (reason) {
        problem = reason as Error;
      }
      if (gone()) return;
      setMoment("talking");
      throw problem;
    });

  /** Works at any moment, also while a reply is being judged. */
  async function stop() {
    if (!task) return;
    const mine = visit.current;
    try {
      const stopped = await stopTask(task);
      if (visit.current === mine) show(stopped);
    } catch (problem) {
      if (visit.current === mine) setError((problem as Error).message);
    }
  }

  function startAgain() {
    visit.current++;
    setTask(null);
    setPlan(null);
    setError("");
    setBusy(false);
    if (task) void abandon(task);
  }

  return {
    helpers,
    plan,
    task,
    callId,
    moment,
    busy,
    error,
    ask,
    approve,
    press,
    answer,
    stop,
    startAgain,
  };
}
