import { motion } from "motion/react";
import { useState } from "react";

import type { Action, Task } from "@/lib/api";
import type { CallMoment } from "@/lib/scene";
import { sampleReplies } from "@/lib/words";

interface Props {
  task: Task;
  moment: CallMoment;
  busy: boolean;
  onAnswer: (answer: { reply?: string; result?: string }) => void;
  onPress: (action: Action) => void;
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

export function OnCall({ task, moment, busy, onAnswer, onPress }: Props) {
  const [reply, setReply] = useState("");
  const call = task.calls[task.calls.length - 1];
  const { name, language } = call.helper;

  if (moment === "ringing") {
    return (
      <div aria-live="polite">
        <p className="eyebrow">Simulated call</p>
        <h1>Calling {name}</h1>
        <p className="lead">In {language}</p>
        <button type="button" className="quiet" disabled={busy} onClick={() => onPress("stop")}>
          Stop the call
        </button>
      </div>
    );
  }

  return (
    <>
      <p className="eyebrow">Simulated call with {name}</p>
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
            Say it
          </button>
        </div>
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
        <button type="button" className="quiet" disabled={busy} onClick={() => onPress("stop")}>
          Stop the call
        </button>
        <span aria-live="polite">{moment === "thinking" && `Did ${name} really agree?`}</span>
      </div>
    </>
  );
}
