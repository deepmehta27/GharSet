import { motion } from "motion/react";
import { useState } from "react";

import { type Call, hearReply, type Task } from "@/lib/api";
import type { CallMoment } from "@/lib/scene";
import { useMic } from "@/lib/useMic";
import { kindOfCall, sampleReplies } from "@/lib/words";

import { Mic, MicNote } from "./Mic";

interface Props {
  task: Task;
  moment: CallMoment;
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

export function OnCall({ task, moment, saying, busy, onAnswer, onStop }: Props) {
  const [reply, setReply] = useState("");
  const call = task.calls[task.calls.length - 1];
  const { name, language } = call.helper;
  // Like on the phone: what you said is said. The next screen shows what we heard.
  const mic = useMic(
    (recording) => hearReply(task, call, recording),
    (reply) => onAnswer({ reply }),
  );

  if (moment === "ringing") {
    return (
      <div aria-live="polite">
        <p className="eyebrow">{kindOfCall(call)}</p>
        <h1>Calling {name}</h1>
        <p className="lead">In {language}</p>
        <button type="button" className="quiet" onClick={onStop}>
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
          if (reply.trim()) onAnswer({ reply: reply.trim() });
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
            onChange={(event) => setReply(event.target.value)}
          />
          <button type="submit" className="main" disabled={busy || !reply.trim()}>
            Send
          </button>
        </div>
        <Mic mic={mic} disabled={busy} />
        <MicNote mic={mic} />
        <div className="chips">
          {sampleReplies(task.arrive_at).map((sample) => (
            <button
              key={sample}
              type="button"
              disabled={busy}
              onClick={() => onAnswer({ reply: sample })}
            >
              {sample}
            </button>
          ))}
          <button type="button" disabled={busy} onClick={() => onAnswer({ result: "no_answer" })}>
            Don&apos;t pick up
          </button>
        </div>
        <button
          type="button"
          className="second"
          disabled={busy}
          onClick={() => onAnswer({ result: "connected" })}
        >
          Play the scripted answer
        </button>
      </form>
      <div className="row">
        <button type="button" className="quiet" onClick={onStop}>
          Stop the call
        </button>
        <span aria-live="polite">{moment === "thinking" && `Did ${name} really agree?`}</span>
      </div>
    </>
  );
}
