"use client";

import { AnimatePresence, motion, MotionConfig } from "motion/react";
import { useEffect, useMemo } from "react";

import { sceneFor, toneFor } from "@/lib/scene";
import type { Scene } from "@/lib/stage";
import { useHouse } from "@/lib/useHouse";

import { Ask } from "./Ask";
import { CheckPlan } from "./CheckPlan";
import { House } from "./House";
import { OnCall } from "./OnCall";
import { Result } from "./Result";
import { Stage } from "./Stage";

export function App() {
  const flow = useHouse();
  const { task, plan, jobs, isHouse, callId, moment, saying, busy, error } = flow;

  // The list is new on every render, but the scene only changes with the state of the calls.
  const state = JSON.stringify(sceneFor(task, moment, jobs));
  const scene = useMemo(() => JSON.parse(state) as Scene, [state]);
  const start = isHouse ? "house" : "ask";
  const screen = !task ? (plan ? "plan" : start) : (callId ?? `${task.id}-${task.version}`);

  // On a phone the next screen would otherwise open halfway down.
  useEffect(() => {
    window.scrollTo({ top: 0 });
  }, [screen]);

  return (
    <MotionConfig reducedMotion="user" transition={{ duration: 0.45, ease: [0.22, 1, 0.36, 1] }}>
      <main className="app" data-tone={toneFor(task, jobs)}>
        <Stage scene={scene} />
        <header className="top">
          <button type="button" className="brand" onClick={flow.startAgain}>
            GharSet
          </button>
          <div>
            <button type="button" className="tag" aria-pressed={!flow.quiet} onClick={flow.toggleSound}>
              {flow.quiet ? "Sound off" : "Sound on"}
            </button>
            {(task?.simulated ?? true) && <span className="tag">Demo. No phone rings.</span>}
          </div>
        </header>
        <div className="column">
          {flow.note && (
            <p className="note" role="alert">
              {flow.note}
              <button type="button" onClick={flow.closeNote}>
                OK
              </button>
            </p>
          )}
          <AnimatePresence mode="wait" initial={false}>
            <motion.section
              key={screen}
              className="screen"
              initial={{ opacity: 0, y: 24 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -14, transition: { duration: 0.2 } }}
            >
              {screen === "ask" && (
                <Ask
                  helpers={flow.helpers}
                  busy={busy}
                  onAsk={flow.ask}
                  onHeard={flow.listener.spoken}
                />
              )}
              {screen === "house" && (
                <House
                  jobs={jobs}
                  notes={flow.notes}
                  busy={busy}
                  calling={flow.calling}
                  onCall={flow.call}
                  onOpen={flow.show}
                  onStartAgain={flow.startAgain}
                />
              )}
              {!task && plan && (
                <CheckPlan
                  plan={plan}
                  helpers={flow.helpers}
                  speaks={flow.speaks}
                  busy={busy}
                  onApprove={flow.approve}
                  onStartAgain={flow.startAgain}
                  onBack={isHouse ? flow.back : undefined}
                />
              )}
              {task && callId && (
                <OnCall
                  task={task}
                  moment={moment}
                  yourTurn={flow.yourTurn}
                  saying={saying}
                  busy={busy}
                  onAnswer={flow.answer}
                  onStop={flow.stop}
                />
              )}
              {task && !callId && (
                <Result
                  task={task}
                  language={flow.listener.language}
                  onLanguage={flow.listener.pick}
                  asked={flow.listener.asked}
                  busy={busy}
                  onPress={flow.press}
                  onStartAgain={flow.startAgain}
                  // Without the click, which is not a changed plan.
                  onBack={isHouse ? () => flow.back() : undefined}
                />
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
