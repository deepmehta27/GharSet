import { motion } from "motion/react";
import { useEffect, useRef, useState } from "react";

import { type Action, type Call, hearAnswer, type Task } from "@/lib/api";
import { useMic } from "@/lib/useMic";
import {
  accepted,
  callTitle,
  capital,
  CHECKS,
  dayNumber,
  keepTimes,
  kindOfCall,
  OWN_NAMES,
  passed,
  sayDay,
  sayTime,
  title,
  weekday,
} from "@/lib/words";

import { Mic, MicNote } from "./Mic";

const PRIVACY =
  "You can also just say yes. Your voice goes to Sarvam to be written down. We don't keep it.";

interface Props {
  task: Task;
  /** What the user speaks. The result is told in it. */
  language: string;
  onLanguage: (language: string) => void;
  /** We told them the result out loud, so the microphone can open. */
  asked: boolean;
  busy: boolean;
  onPress: (action: Action) => void;
  onStartAgain: () => void;
  /** Only if the request was for more than one helper. */
  onBack?: () => void;
}

function Checks({ call, agreed }: { call: Call; agreed: boolean }) {
  const { verdict } = call;
  if (!verdict) return null;
  return (
    <ul className="checks">
      {CHECKS.map(({ name, label }, index) => {
        const yours = agreed && name === "Same day and time";
        const result = yours || passed(verdict, name);
        const said = verdict.checks.find((check) => check.name === name)?.detail;
        const detail = yours ? `${said}, and you agreed` : said;
        return (
          <motion.li
            key={name}
            initial={{ opacity: 0, x: -10 }}
            animate={{ opacity: 1, x: 0 }}
            transition={{ delay: 0.35 + (CHECKS.length - index) * 0.16 }}
          >
            <span>
              {label}
              {detail && <small>{detail}</small>}
            </span>
            <b data-passed={result ?? "unknown"}>
              {result === null ? "Not checked" : result ? "Yes" : "No"}
            </b>
          </motion.li>
        );
      })}
    </ul>
  );
}

export function Result(props: Props) {
  const { task, language, onLanguage, asked, busy, onPress, onStartAgain, onBack } = props;
  const [pressed, setPressed] = useState<Action>();
  const [heard, setHeard] = useState("");
  const press = (action: Action) => {
    setPressed(action);
    onPress(action);
  };
  const mic = useMic(
    (recording) => hearAnswer(task, recording),
    ({ text, yes }) => {
      if (yes) press(task.options[0].action);
      else setHeard(text);
    },
  );
  // It opens by itself once after we asked, and never after they already did something.
  const opened = useRef(false);
  const yourTurn = task.can_say_yes && asked;
  useEffect(() => {
    if (!yourTurn || opened.current) return;
    opened.current = true;
    mic.open();
  }, [yourTurn, mic]);
  const closeMic = () => {
    opened.current = true;
    mic.cancel();
  };
  const call = task.calls.at(-1);
  const agreed = accepted(task);
  const earlier = task.calls.slice(0, -1);
  const told = language === "English" ? undefined : task.says[language];
  const over = ["confirmed", "failed", "cancelled"].includes(task.status);

  return (
    <>
      <div className="what">
        <span className="date" aria-hidden="true">
          <i>{weekday(task.day)}</i>
          {dayNumber(task.day)}
        </span>
        <div>
          <strong>{title(task.occasion, task.people, task.helper)}</strong>
          <span>
            {sayDay(task.day)}, {sayTime(task.arrive_at)}
          </span>
        </div>
      </div>
      {told ? (
        <>
          <h1 className="told" aria-live="polite">
            {told}
          </h1>
          <p className="lead">{keepTimes(task.headline)}</p>
        </>
      ) : (
        <h1 aria-live="polite">{keepTimes(task.headline)}</h1>
      )}
      <div className="actions">
        {task.options.map(({ action, label }, index) => (
          <button
            key={action}
            type="button"
            className={index === 0 ? "main" : action === "stop" ? "quiet" : "second"}
            disabled={busy}
            aria-busy={busy && pressed === action}
            onClick={() => {
              closeMic();
              press(action);
            }}
          >
            {busy && pressed === action ? label.replace(/^Call /, "Calling ") : label}
          </button>
        ))}
        {over && !onBack && (
          <button type="button" className="main" onClick={onStartAgain}>
            Plan something else
          </button>
        )}
        {onBack && (
          <button
            type="button"
            className={over ? "main" : "quiet"}
            disabled={busy && task.status !== "cancelled"}
            onClick={() => {
              closeMic();
              onBack();
            }}
          >
            Back to the house
          </button>
        )}
      </div>
      {task.can_say_yes && (
        <div className="answer">
          <Mic mic={mic} disabled={busy} />
          <MicNote mic={mic} note={PRIVACY} />
          {heard && mic.state === "off" && !busy && (
            <p role="alert">
              I heard “{heard}”, so I didn&apos;t book anything. Tap what you want, or say yes.
            </p>
          )}
        </div>
      )}
      {language in task.says && (
        <label className="tell">
          Tell me in
          <select value={language} onChange={(event) => {
              // We tell them again. The microphone must not hear that, only what they say after it.
              closeMic();
              opened.current = false;
              onLanguage(event.target.value);
            }}>
            {Object.entries(OWN_NAMES).map(([name, own]) => (
              <option key={name} value={name}>
                {own}
              </option>
            ))}
          </select>
        </label>
      )}
      {call && (
        <article
          className="card verdict"
          data-outcome={agreed ? "confirmed" : (call.verdict?.outcome ?? "none")}
        >
          <header>
            <span className="face" aria-hidden="true">
              {call.helper.name[0]}
            </span>
            <span>
              <b>{call.helper.name}</b>
              <small>
                {capital(call.helper.role)}, speaks {call.helper.language}
              </small>
            </span>
            <span className="tag">
              {kindOfCall(call)}
              {call.verdict?.saved && ", saved answer"}
            </span>
          </header>
          {call.reply && <blockquote>“{call.reply}”</blockquote>}
          {call.reply_en && (
            <p className="meaning">
              {call.reply_en}
              {call.translated && <small> Translated by Sarvam Mayura</small>}
            </p>
          )}
          <h2>{agreed ? "A yes you both agreed on" : callTitle(call)}</h2>
          {call.verdict && <p className="reason">{call.verdict.reason}</p>}
          <Checks call={call} agreed={agreed} />
        </article>
      )}
      {earlier.length > 0 && (
        <ol className="earlier" aria-label="Earlier calls">
          {earlier.map((item) => (
            <li key={item.id}>
              <b>{item.helper.name}</b>
              <span>{item.reply ? `“${item.reply}”` : callTitle(item)}</span>
              {item.reply && <em>{callTitle(item)}</em>}
            </li>
          ))}
        </ol>
      )}
    </>
  );
}
