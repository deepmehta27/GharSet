"use client";

import { AnimatePresence, motion, MotionConfig } from "motion/react";
import { useEffect, useMemo } from "react";

import { sceneFor, toneFor } from "@/lib/scene";
import { useFlow } from "@/lib/useFlow";

import { Ask } from "./Ask";
import { CheckPlan } from "./CheckPlan";
import { OnCall } from "./OnCall";
import { Result } from "./Result";
import { Stage } from "./Stage";

export function App() {
  const flow = useFlow();
  const { task, plan, callId, moment, saying, busy, error } = flow;

  const scene = useMemo(() => sceneFor(task, moment), [task, moment]);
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
              {!task && !plan && <Ask helpers={flow.helpers} busy={busy} onAsk={flow.ask} />}
              {!task && plan && (
                <CheckPlan
                  plan={plan}
                  helpers={flow.helpers}
                  busy={busy}
                  onApprove={flow.approve}
                  onBack={flow.startAgain}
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
                  busy={busy}
                  onPress={flow.press}
                  onStartAgain={flow.startAgain}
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
