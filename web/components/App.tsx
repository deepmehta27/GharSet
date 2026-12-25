"use client";

import { AnimatePresence, motion, MotionConfig } from "motion/react";
import { useEffect, useMemo, useState } from "react";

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
} from "@/lib/api";
import { type CallMoment, sceneFor, toneFor } from "@/lib/scene";

import { Ask } from "./Ask";
import { CheckPlan } from "./CheckPlan";
import { OnCall } from "./OnCall";
import { Result } from "./Result";
import { Stage } from "./Stage";

const RINGING_MS = 2200;

export function App() {
  const [helpers, setHelpers] = useState<Helper[]>([]);
  const [plan, setPlan] = useState<Plan | null>(null);
  const [task, setTask] = useState<Task | null>(null);
  const [moment, setMoment] = useState<CallMoment>("ringing");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const scene = useMemo(() => sceneFor(task, moment), [task, moment]);
  const callId = task?.status === "calling" ? task.calls.at(-1)?.id : undefined;

  useEffect(() => {
    getHelpers().then(setHelpers, (problem: Error) => setError(problem.message));
  }, []);

  // Let the phone ring for a moment before they pick up.
  useEffect(() => {
    if (!callId) return;
    setMoment("ringing");
    const timer = setTimeout(() => setMoment("talking"), RINGING_MS);
    return () => clearTimeout(timer);
  }, [callId]);

  async function run(work: () => Promise<void>) {
    if (busy) return;
    setBusy(true);
    setError("");
    try {
      await work();
    } catch (problem) {
      setError((problem as Error).message);
    } finally {
      setBusy(false);
    }
  }

  const ask = (text: string) => run(async () => setPlan(await makePlan(text)));

  const approve = (details: TaskDetails) =>
    run(async () => setTask(await pressButton(await createTask(details), "call")));

  const press = (action: Action) =>
    run(async () => {
      if (!task) return;
      try {
        setTask(await pressButton(task, action));
      } catch (problem) {
        // Maybe it moved on in another tab. Show what is true now.
        setTask(await readTask(task.id));
        throw problem;
      }
    });

  const answer = (reply: { reply?: string; result?: string }) =>
    run(async () => {
      const call = task?.calls.at(-1);
      if (!task || !call) return;
      setMoment("thinking");
      try {
        setTask(await playHelper(task, call, reply));
      } catch (problem) {
        setMoment("talking");
        throw problem;
      }
    });

  const startAgain = () => {
    setTask(null);
    setPlan(null);
    setError("");
  };

  const screen = !task ? (plan ? "plan" : "ask") : (callId ?? `${task.id}-${task.version}`);

  // On a phone the next screen would otherwise open halfway down.
  useEffect(() => {
    window.scrollTo({ top: 0 });
  }, [screen]);

  return (
    <MotionConfig reducedMotion="user" transition={{ duration: 0.45, ease: [0.22, 1, 0.36, 1] }}>
      <main className="app" data-tone={toneFor(task)}>
        <Stage scene={scene} />
        <header className="top">
          <button type="button" className="brand" onClick={startAgain}>
            GharSet
          </button>
          <span className="tag">Demo. No phone rings.</span>
        </header>
        <div className="column">
          <AnimatePresence mode="wait" initial={false}>
            <motion.section
              key={screen}
              className="screen"
              initial={{ opacity: 0, y: 24 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -14, transition: { duration: 0.2 } }}
            >
              {!task && !plan && <Ask helpers={helpers} busy={busy} onAsk={ask} />}
              {!task && plan && (
                <CheckPlan
                  plan={plan}
                  helpers={helpers}
                  busy={busy}
                  onApprove={approve}
                  onBack={startAgain}
                />
              )}
              {task && callId && (
                <OnCall task={task} moment={moment} busy={busy} onAnswer={answer} onPress={press} />
              )}
              {task && !callId && (
                <Result task={task} busy={busy} onPress={press} onStartAgain={startAgain} />
              )}
              {error && (
                <p className="error" role="alert">
                  {error}
                </p>
              )}
            </motion.section>
          </AnimatePresence>
        </div>
      </main>
    </MotionConfig>
  );
}
