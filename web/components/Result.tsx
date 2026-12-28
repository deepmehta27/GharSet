import { motion } from "motion/react";
import { useEffect, useRef, useState } from "react";

import { type Action, type Call, hearAnswer, type Task } from "@/lib/api";
import { callTitle, meaningOf, useTalk } from "@/lib/talk";
import { useMic } from "@/lib/useMic";
import { accepted, CHECKS, keepTimes, OWN_NAMES, passed } from "@/lib/words";

import { Face } from "./Face";
import { Mic, MicNote } from "./Mic";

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

/** On a phone the three checks are one tap away. Next to the house there is room for them. */
const hasRoom = () => window.matchMedia?.("(width >= 1000px)").matches ?? true;

function Checks({ call, agreed }: { call: Call; agreed: boolean }) {
  const t = useTalk();
  const { verdict } = call;
  if (!verdict) return null;
  return (
    <ul className="checks">
      {CHECKS.map((name, index) => {
        const yours = agreed && name === "Same day and time";
        const result = yours || passed(verdict, name);
        const said = verdict.checks.find((check) => check.name === name)?.detail;
        const detail = said && t.result.detail(said, yours);
        return (
          <motion.li
            key={name}
            initial={{ opacity: 0, x: -10 }}
            animate={{ opacity: 1, x: 0 }}
            transition={{ delay: 0.35 + (CHECKS.length - index) * 0.16 }}
          >
            <span>
              {t.result.checks[name]}
              {detail && <small>{detail}</small>}
            </span>
            <b data-passed={result ?? "unknown"}>
              {result === null
                ? t.result.passed.unknown
                : result
                  ? t.result.passed.yes
                  : t.result.passed.no}
            </b>
          </motion.li>
        );
      })}
    </ul>
  );
}

export function Result(props: Props) {
  const { task, language, onLanguage, asked, busy, onPress, onStartAgain, onBack } = props;
  const t = useTalk();
  const [pressed, setPressed] = useState<Action>();
  const [heard, setHeard] = useState("");
  const [why] = useState(hasRoom);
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
  const meaning = call && meaningOf(call, t.lang);
  const agreed = accepted(task);
  const earlier = task.calls.slice(0, -1);
  const headline = t.headline(task);
  // In what they speak. The headline below it is in the language of the screen.
  const said = language === "English" ? undefined : task.says[language];
  const told = said && keepTimes(said);
  const over = ["confirmed", "failed", "cancelled"].includes(task.status);
  const sure = task.status === "confirmed";
  const other = call?.verdict?.outcome === "counter_offer" && !over;
  const [day, time] = call?.planned_for.split("T") ?? [];
  const what = t.what(task.occasion, task.people);

  return (
    <>
      <div className="person">
        <Face helper={call?.helper ?? task.helper} big sure={sure} />
        <div>
          <strong>{t.name((call?.helper ?? task.helper).name)}</strong>
          {!other && <span>{t.when({ day: task.day, time: task.arrive_at })}</span>}
          {what && <span>{what}</span>}
        </div>
      </div>
      <h1 className={told || t.lang !== "en" ? "told" : undefined} aria-live="polite">
        {told ?? headline}
      </h1>
      {told && told !== headline && <p className="lead">{headline}</p>}
      {other && <p className="lead">{t.result.asked(t.when({ day, time }))}</p>}
      {task.can_say_yes && (
        <div className="answer">
          <Mic mic={mic} disabled={busy} />
          {mic.error && <MicNote mic={mic} />}
          {heard && mic.state === "off" && !busy && <p role="alert">{t.result.heard(heard, task.yes_calls)}</p>}
        </div>
      )}
      <div className="actions">
        {task.options.map(({ action, label }, index) => {
          // "Is that OK?" has two answers, and the no is as easy to find as the yes.
          const no = action === "stop" && task.can_say_yes && !task.yes_calls;
          const says = no ? t.result.no : t.say(label);
          return (
            <button
              key={action}
              type="button"
              className={index === 0 ? "main" : action === "stop" && !no ? "quiet" : "second"}
              disabled={busy}
              aria-busy={busy && pressed === action}
              onClick={() => {
                closeMic();
                press(action);
              }}
            >
              {busy && pressed === action ? t.result.calling(says) : says}
            </button>
          );
        })}
        {over && !onBack && (
          <button type="button" className="main" onClick={onStartAgain}>
            {t.house.next}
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
            {t.plan.back}
          </button>
        )}
      </div>
      {language in task.says && (
        <label className="tell">
          {t.result.tellMe}
          <select
            value={language}
            onChange={(event) => {
              // We tell them again. The microphone must not hear that, only what they say after it.
              closeMic();
              opened.current = false;
              onLanguage(event.target.value);
            }}
          >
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
          {call.reply && <blockquote>“{call.reply}”</blockquote>}
          {meaning && (
            <p className="meaning" lang={meaning.lang}>
              {meaning.text}
              {meaning.translated && <small> {t.result.translated}</small>}
            </p>
          )}
          {!meaning && call.meaning_due && (
            <p className="meaning checking" role="status">
              {t.result.translating}
              <span aria-hidden="true">
                <i />
                <i />
                <i />
              </span>
            </p>
          )}
          <h2>{agreed ? t.result.both : callTitle(call, t)}</h2>
          {call.verdict && (
            <details open={why}>
              <summary>{t.result.why}</summary>
              {t.lang === "en" && <p className="reason">{call.verdict.reason}</p>}
              <Checks call={call} agreed={agreed} />
            </details>
          )}
          <p className="kind">
            {call.simulated ? t.call.simulated : t.call.real}
            {call.verdict?.saved && `, ${t.result.savedCall}`}
          </p>
        </article>
      )}
      {earlier.length > 0 && (
        <ol className="earlier" aria-label={t.result.earlier}>
          {earlier.map((item) => (
            <li key={item.id}>
              <b>{t.name(item.helper.name)}</b>
              <span>{item.reply ? `“${item.reply}”` : callTitle(item, t)}</span>
              {item.reply && <em>{callTitle(item, t)}</em>}
            </li>
          ))}
        </ol>
      )}
      {task.can_say_yes && <p className="mic-note">{t.result.speak}</p>}
    </>
  );
}
