import { motion } from "motion/react";
import { useEffect, useRef, useState } from "react";

import { type Call, hearReply, type Task } from "@/lib/api";
import type { CallMoment } from "@/lib/scene";
import { useMic } from "@/lib/useMic";
import { kindOfCall, sampleReplies } from "@/lib/words";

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

export function OnCall({ task, moment, yourTurn, saying, busy, onAnswer, onStop }: Props) {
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
      <div aria-live="polite">
        <p className="eyebrow">{kindOfCall(call)}</p>
        <h1>Calling {name}</h1>
        <p className="lead">In {language}</p>
        <button type="button" className="quiet" onClick={stop}>
          Stop the call
        </button>
      </div>
    );
  }

  if (saying) {
    return (
      <>
        <p className="eyebrow">{name} says</p>
        <Spoken text={saying.reply ?? ""} />
        <p className="lead">{saying.reply_en}</p>
        <button type="button" className="quiet" onClick={onStop}>
          Stop here
        </button>
      </>
    );
  }

  if (moment === "thinking") {
    return (
      <>
        <p className="eyebrow">{reply ? `${name} said` : `${name} is answering`}</p>
        {reply && <p className="spoken">{reply}</p>}
        <p className="lead checking" role="status">
          {reply ? "Checking if that's a real yes" : "One moment"}
          <span aria-hidden="true">
            <i />
            <i />
            <i />
          </span>
        </p>
        <button type="button" className="quiet" onClick={stop}>
          Stop the call
        </button>
      </>
    );
  }

  return (
    <>
      <p className="eyebrow">
        {kindOfCall(call)} with {name}
      </p>
      <Spoken text={call.question} />
      <p className="lead">{call.question_en}</p>
      <form
        className="card play"
        onSubmit={(event) => {
          event.preventDefault();
          if (reply.trim()) answer({ reply: reply.trim() });
        }}
      >
        <label htmlFor="reply">You are {name}. What do you say?</label>
        <div className="say">
          <input
            id="reply"
            value={reply}
            maxLength={400}
            autoComplete="off"
            placeholder="Any language. Try to fool it."
            disabled={busy}
            onChange={(event) => {
              // They chose to type. A TV in the background must not answer for them.
              closeMic();
              setReply(event.target.value);
            }}
          />
          <button type="submit" className="main" disabled={busy || !reply.trim()}>
            Send
          </button>
        </div>
        <Mic mic={mic} disabled={busy} />
        <MicNote mic={mic} />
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
            Don&apos;t pick up
          </button>
        </div>
        <button
          type="button"
          className="second"
          disabled={busy}
          onClick={() => answer({ result: "connected" })}
        >
          Play the scripted answer
        </button>
      </form>
      <div className="row">
        <button type="button" className="quiet" onClick={stop}>
          Stop the call
        </button>
      </div>
    </>
  );
}
