import { motion } from "motion/react";
import { useEffect, useRef, useState } from "react";

import { type Call, hearReply, type Task } from "@/lib/api";
import type { CallMoment } from "@/lib/scene";
import { meaningOf, useTalk } from "@/lib/talk";
import { useMic } from "@/lib/useMic";
import { sampleReplies } from "@/lib/words";

import { Face } from "./Face";
import { Mic, MicNote } from "./Mic";

interface Props {
  task: Task;
  moment: CallMoment;
  /** The caller has asked, so the microphone can open. */
  yourTurn: boolean;
  /** The scripted answer, while we hear it. */
  saying: Call | null;
  busy: boolean;
  onAnswer: (answer: { reply?: string; result?: string }) => void;
  onStop: () => void;
}

/** The words appear one by one, as if they were being spoken. */
function Spoken({ text }: { text: string }) {
  return (
    <p className="spoken" aria-label={text}>
      {text.split(" ").map((word, index) => (
        <motion.span
          key={`${index}-${word}`}
          aria-hidden="true"
          initial={{ opacity: 0, y: 8, filter: "blur(4px)" }}
          animate={{ opacity: 1, y: 0, filter: "blur(0px)" }}
          transition={{ delay: index * 0.11, duration: 0.3 }}
        >
          {word}{" "}
        </motion.span>
      ))}
    </p>
  );
}

/** A simulated call, in which the user plays the helper. For a real one there is RealCall. */
export function OnCall({ task, moment, yourTurn, saying, busy, onAnswer, onStop }: Props) {
  const t = useTalk();
  const [reply, setReply] = useState("");
  const call = task.calls[task.calls.length - 1];
  const { name, language } = call.helper;
  // Like on the phone: what you said is said. The next screen shows what we heard.
  const mic = useMic(
    (recording) => hearReply(task, call, recording),
    (heard) => {
      setReply(heard);
      onAnswer({ reply: heard });
    },
  );

  // It opens by itself once in every call, and never after they already did something.
  const opened = useRef(false);
  useEffect(() => {
    if (!yourTurn || opened.current) return;
    opened.current = true;
    mic.open();
  }, [yourTurn, mic]);

  const closeMic = () => {
    opened.current = true;
    mic.cancel();
  };
  // Any other answer replaces what they were saying.
  const answer: Props["onAnswer"] = (other) => {
    closeMic();
    setReply(other.reply ?? "");
    onAnswer(other);
  };
  const stop = () => {
    closeMic();
    onStop();
  };

  if (moment === "ringing") {
    return (
      <div className="caller" aria-live="polite">
        <Face helper={call.helper} big live />
        <p className="eyebrow">{t.call.simulated}</p>
        <h1>{t.call.calling(name)}</h1>
        <p className="lead">{t.call.language(language)}</p>
        <button type="button" className="quiet" onClick={stop}>
          {t.call.stop}
        </button>
      </div>
    );
  }

  if (saying) {
    return (
      <div className="caller">
        <Face helper={call.helper} big live />
        <p className="eyebrow">{t.call.says(name)}</p>
        <Spoken text={saying.reply ?? ""} />
        <p className="lead">{meaningOf(saying, t.lang)?.text}</p>
        <button type="button" className="quiet" onClick={onStop}>
          {t.call.stopHere}
        </button>
      </div>
    );
  }

  if (moment === "thinking") {
    return (
      <div className="caller">
        <Face helper={call.helper} big />
        <p className="eyebrow">{reply ? t.call.said(name) : t.call.answering(name)}</p>
        {reply && <p className="spoken">{reply}</p>}
        <p className="lead checking" role="status">
          {reply ? t.call.checking : t.call.moment}
          <span aria-hidden="true">
            <i />
            <i />
            <i />
          </span>
        </p>
        <button type="button" className="quiet" onClick={stop}>
          {t.call.stop}
        </button>
      </div>
    );
  }

  return (
    <>
      <p className="eyebrow">{t.call.with(t.call.simulated, name)}</p>
      <Spoken text={call.question} />
      <p className="lead">{t.call.meaning(call.question_en, call.planned_for)}</p>
      <form
        className="card play"
        onSubmit={(event) => {
          event.preventDefault();
          if (reply.trim()) answer({ reply: reply.trim() });
        }}
      >
        <div className="person">
          <Face helper={call.helper} live />
          <label htmlFor="reply">{t.call.you(name)}</label>
        </div>
        <Mic mic={mic} disabled={busy} />
        <div className="chips">
          {sampleReplies(task.arrive_at, language).map((sample) => (
            <button
              key={sample}
              type="button"
              disabled={busy}
              onClick={() => answer({ reply: sample })}
            >
              {sample}
            </button>
          ))}
          <button type="button" disabled={busy} onClick={() => answer({ result: "no_answer" })}>
            {t.call.silent}
          </button>
        </div>
        <div className="say">
          <input
            id="reply"
            value={reply}
            maxLength={400}
            autoComplete="off"
            placeholder={t.call.placeholder}
            disabled={busy}
            onChange={(event) => {
              // They chose to type. A TV in the background must not answer for them.
              closeMic();
              setReply(event.target.value);
            }}
          />
          <button type="submit" className="main" disabled={busy || !reply.trim()}>
            {t.call.send}
          </button>
        </div>
        <button
          type="button"
          className="second"
          disabled={busy}
          onClick={() => answer({ result: "connected" })}
        >
          {t.call.scripted}
        </button>
        <MicNote mic={mic} />
      </form>
      <div className="row">
        <button type="button" className="quiet" onClick={stop}>
          {t.call.stop}
        </button>
      </div>
    </>
  );
}
