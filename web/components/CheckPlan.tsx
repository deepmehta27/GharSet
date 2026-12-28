import { type ReactNode, useState } from "react";

import type { Helper, Plan, TaskDetails } from "@/lib/api";
import { useTalk } from "@/lib/talk";
import { type Draft, draftOf } from "@/lib/useHouse";
import { clockNow, dayFromToday, LANGUAGES } from "@/lib/words";

import { Face } from "./Face";

const MAX_OCCASION = 60;
const DAYS = Array.from({ length: 8 }, (_, days) => days);
/** When helpers usually come. Every other time can be typed. */
const TIMES = ["07:00", "08:00", "09:00", "10:00", "16:00", "17:00", "18:00", "19:00", "20:00"];
/** The questions that the screen asks by itself, because the answer is still missing. */
const OBVIOUS = ["Who should I call?", "Which day should they come?", "What time should they come?"];

interface Props {
  plan: Plan;
  helpers: Helper[];
  /** The language that was picked on the first screen, if any. */
  speaks?: string;
  /** Their request, if they said or typed one. */
  said?: string;
  busy: boolean;
  onApprove: (details: TaskDetails) => void;
  onStartAgain: () => void;
  /** Only if the request was for more than one helper. Takes what is in the form with it. */
  onBack?: (draft: Draft) => void;
}

interface ChipsProps {
  name: string;
  label: string;
  options: { value: string; show: ReactNode }[];
  value: string;
  onPick: (value: string) => void;
  children?: ReactNode;
}

/** One question, with big answers to tap. */
function Chips({ name, label, options, value, onPick, children }: ChipsProps) {
  return (
    <fieldset className="pick">
      <legend>{label}</legend>
      <div>
        {options.map((option) => (
          <label key={option.value}>
            <input
              type="radio"
              name={name}
              value={option.value}
              checked={option.value === value}
              onChange={() => onPick(option.value)}
            />
            <span>{option.show}</span>
          </label>
        ))}
        {children}
      </div>
    </fieldset>
  );
}

/** "Is 6 in the morning or the evening?" has exactly two answers. */
function twoTimes(questions: string[]): string[] {
  const hour = Number(questions.join(" ").match(/Is (\d+) in the morning/)?.[1]);
  return hour ? [hour % 12, (hour % 12) + 12].map((h) => `${String(h).padStart(2, "0")}:00`) : [];
}

export function CheckPlan(props: Props) {
  const { plan, helpers, speaks, said, busy, onApprove, onStartAgain, onBack } = props;
  const t = useTalk();
  const draft = draftOf(plan);
  const [helperId, setHelperId] = useState(draft.helper_id);
  const [language, setLanguage] = useState(draft.language);
  const [day, setDay] = useState(draft.day);
  const [time, setTime] = useState(draft.arrive_at);
  const [occasion, setOccasion] = useState((plan.occasion ?? "").slice(0, MAX_OCCASION));
  const [people, setPeople] = useState(plan.people ? String(plan.people) : "");
  // First only what is missing. Everything else is one tap away, and a question stays on the
  // screen after it was answered, so the answer can be changed.
  const [everything, setEverything] = useState(!!onBack);
  const [missing] = useState({
    who: !draft.helper_id,
    when: !draft.day || !draft.arrive_at || plan.questions.length > 0,
  });

  const helper = helpers.find((h) => h.id === helperId);
  const ready = !!(helper && day && time);
  const details: Draft = {
    helper_id: helperId,
    language,
    day,
    arrive_at: time,
    occasion: occasion.trim() || null,
    people: people ? Number(people) : null,
  };
  const pickHelper = (id: string) => {
    const chosen = helpers.find((h) => h.id === id);
    setHelperId(id);
    // Everyone starts with their own language, unless one was picked for this request.
    setLanguage(chosen ? (speaks ?? chosen.language) : "");
  };

  const either = twoTimes(plan.questions);
  const usual = either.length ? either : TIMES;
  const times = (usual.includes(time) || !time ? usual : [...usual, time].sort()).filter(
    (clock) => clock === time || day !== dayFromToday(0) || clock > clockNow(),
  );
  const notes = plan.questions.filter((question) => !OBVIOUS.includes(question));
  const what = t.what(occasion.trim() || null, details.people);
  const { labels } = t.plan;

  return (
    <>
      <h1 aria-live="polite">
        {!helper
          ? t.plan.who
          : !day
            ? t.plan.day(helper.name)
            : !time
              ? t.plan.time(helper.name)
              : t.plan.ready(helper.name)}
      </h1>
      {said && (
        <p className="you-said">
          {t.home.you} <q>{said}</q>
        </p>
      )}
      {notes.length > 0 && (
        <ul className="notes ask-you">
          {notes.map((question) => (
            <li key={question}>{t.say(question)}</li>
          ))}
        </ul>
      )}
      <form
        className="card plan"
        onSubmit={(event) => {
          event.preventDefault();
          if (ready) onApprove(details);
        }}
      >
        <div className="person">
          <Face helper={helper} />
          <div>
            <h2>{helper ? t.name(helper.name) : t.house.who}</h2>
            {helper && <small>{t.job({ ...helper, language })}</small>}
            <p className="when">{t.when({ day, time })}</p>
            {what && <p>{what}</p>}
          </div>
          {!everything && (
            <button type="button" className="quiet" onClick={() => setEverything(true)}>
              {t.plan.change}
            </button>
          )}
        </div>
        {(everything || missing.who) && (
          <Chips
            name="who"
            label={labels.who}
            value={helperId}
            onPick={pickHelper}
            options={helpers.map((h) => ({ value: h.id, show: t.name(h.name) }))}
          />
        )}
        {(everything || missing.when) && (
          <>
            <Chips
              name="day"
              label={labels.day}
              value={day}
              onPick={setDay}
              options={DAYS.map((days) => dayFromToday(days)).map((date) => ({
                value: date,
                show: t.day(date),
              }))}
            />
            <Chips
              name="time"
              label={labels.time}
              value={time}
              onPick={setTime}
              options={times.map((clock) => ({ value: clock, show: t.time(clock) }))}
            >
              <label className="other">
                {labels.other}
                <input
                  type="time"
                  value={time}
                  onChange={(event) => setTime(event.target.value)}
                />
              </label>
            </Chips>
          </>
        )}
        {everything && (
          <div className="more">
            <label>
              {labels.speaks}
              <select
                value={language}
                onChange={(event) => setLanguage(event.target.value)}
                disabled={!helper}
              >
                {!helper && <option value="" />}
                {LANGUAGES.map((name) => (
                  <option key={name} value={name}>
                    {t.language(name)}
                  </option>
                ))}
              </select>
            </label>
            <label>
              {labels.people}
              <input
                type="number"
                min={1}
                max={500}
                value={people}
                placeholder={labels.optional}
                onChange={(event) => setPeople(event.target.value)}
              />
            </label>
            <label className="wide">
              {labels.occasion}
              <input
                value={occasion}
                maxLength={MAX_OCCASION}
                placeholder={labels.optional}
                onChange={(event) => setOccasion(event.target.value)}
              />
            </label>
          </div>
        )}
        {helper && (
          <button type="submit" className="main go" disabled={busy || !ready} aria-busy={busy}>
            {busy ? t.plan.calling(helper.name) : t.plan.call(helper.name)}
          </button>
        )}
        <p className="promise">{helper?.real ? t.plan.rings(helper.name) : t.plan.promise}</p>
      </form>
      {plan.assumptions.length > 0 && (
        <ul className="notes">
          {plan.assumptions.map((assumption) => (
            <li key={assumption}>{t.say(assumption)}</li>
          ))}
        </ul>
      )}
      <div className="row">
        {onBack ? (
          <button type="button" className="quiet" disabled={busy} onClick={() => onBack(details)}>
            {t.plan.back}
          </button>
        ) : (
          <button type="button" className="quiet" onClick={onStartAgain}>
            {t.startOver}
          </button>
        )}
        {plan.saved && <span className="tag">{t.saved}</span>}
      </div>
    </>
  );
}
