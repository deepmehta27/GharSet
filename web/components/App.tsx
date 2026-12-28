"use client";

import { AnimatePresence, motion, MotionConfig } from "motion/react";
import { useEffect, useMemo, useState } from "react";

import { sceneFor, toneFor } from "@/lib/scene";
import type { Scene } from "@/lib/stage";
import { type Screen, TALK, TalkProvider } from "@/lib/talk";
import { useHouse } from "@/lib/useHouse";
import { useScreen } from "@/lib/useScreen";

import { Ask } from "./Ask";
import { CheckPlan } from "./CheckPlan";
import { House } from "./House";
import { OnCall } from "./OnCall";
import { RealCall } from "./RealCall";
import { Result } from "./Result";
import { Stage } from "./Stage";

interface Props {
  first?: Screen;
  /** They picked that language by hand, on an earlier visit. */
  picked?: boolean;
}

export function App({ first = "English", picked = false }: Props) {
  const language = useScreen(first, picked);
  const t = TALK[language.screen];
  const flow = useHouse(language.screen);
  const { task, plan, jobs, isHouse, callId, moment, saying, busy, error, helpers, board } = flow;

  // One server has only made-up helpers or only real ones.
  const real = task ? !task.simulated : helpers.some((helper) => helper.real);
  const booked = helpers.filter((helper) => helper.id in board).map((helper) => helper.role);
  // The list is new on every render, but the scene only changes with the state of the calls.
  const state = JSON.stringify(sceneFor(task, moment, jobs, booked));
  const scene = useMemo(() => JSON.parse(state) as Scene, [state]);
  const start = isHouse ? "house" : "ask";
  const screen = !task ? (plan ? "plan" : start) : (callId ?? `${task.id}-${task.version}`);

  // The top row stays in sight, so the other language is always one tap away.
  const [scrolled, setScrolled] = useState(false);
  useEffect(() => {
    const look = () => setScrolled(window.scrollY > 4);
    look();
    window.addEventListener("scroll", look, { passive: true });
    return () => window.removeEventListener("scroll", look);
  }, []);

  // On a phone the next screen would otherwise open halfway down.
  useEffect(() => {
    window.scrollTo({ top: 0 });
  }, [screen]);

  return (
    <TalkProvider value={t}>
      <MotionConfig reducedMotion="user" transition={{ duration: 0.45, ease: [0.22, 1, 0.36, 1] }}>
        <main className="app" data-tone={toneFor(task, jobs)} data-lang={t.lang}>
          <Stage scene={scene} />
          <header className={scrolled ? "top scrolled" : "top"}>
            <button type="button" className="brand" onClick={flow.startAgain}>
              GharSet
            </button>
            <div>
              <button
                type="button"
                className="tag"
                lang={TALK[t.other.screen].lang}
                aria-label={t.other.show}
                onClick={() => {
                  language.pick(t.other.screen);
                  flow.listener.pick(t.other.screen);
                }}
              >
                {t.other.label}
              </button>
              <button
                type="button"
                className="tag sound"
                aria-label={flow.quiet ? t.sound.off : t.sound.on}
                aria-pressed={!flow.quiet}
                onClick={flow.toggleSound}
              >
                <svg viewBox="0 0 24 24" aria-hidden="true">
                  <path d="M4 9.5h3.5L12 5.5v13L7.5 14.5H4z" />
                  <path d={flow.quiet ? "M16 9.5l5 5M21 9.5l-5 5" : "M15.5 9a4 4 0 0 1 0 6M18 6.5a8 8 0 0 1 0 11"} />
                </svg>
              </button>
              <span className="tag">{real ? t.real : t.demo}</span>
            </div>
          </header>
          <div className="column">
            {flow.note && (
              <p className="note" role="alert">
                {t.say(flow.note)}
                <button type="button" onClick={flow.closeNote}>
                  {t.ok}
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
                    helpers={helpers}
                    board={board}
                    busy={busy}
                    onAsk={flow.ask}
                    onPick={flow.pick}
                    onHeard={(spoken) => {
                      flow.listener.spoken(spoken);
                      language.spoken(spoken);
                    }}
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
                    helpers={helpers}
                    speaks={flow.speaks}
                    said={flow.said}
                    busy={busy}
                    onApprove={flow.approve}
                    onStartAgain={flow.startAgain}
                    onBack={isHouse ? flow.back : undefined}
                  />
                )}
                {task && callId && real && <RealCall task={task} onStop={flow.stop} />}
                {task && callId && !real && (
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
                    {t.say(error)}
                  </p>
                )}
              </motion.section>
            </AnimatePresence>
          </div>
        </main>
      </MotionConfig>
    </TalkProvider>
  );
}
