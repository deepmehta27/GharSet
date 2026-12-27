import { useState } from "react";

import type { Helper, Plan, TaskDetails } from "@/lib/api";
import { type Draft, draftOf } from "@/lib/useHouse";
import { dayFromToday, LANGUAGES } from "@/lib/words";

const MAX_OCCASION = 60;

interface Props {
  plan: Plan;
  helpers: Helper[];
  /** The language that was picked on the first screen, if any. */
  speaks?: string;
  busy: boolean;
  onApprove: (details: TaskDetails) => void;
  onStartAgain: () => void;
  /** Only if the request was for more than one helper. Takes what is in the form with it. */
  onBack?: (draft: Draft) => void;
}

export function CheckPlan(props: Props) {
  const { plan, helpers, speaks, busy, onApprove, onStartAgain, onBack } = props;
  const draft = draftOf(plan);
  const [helperId, setHelperId] = useState(draft.helper_id);
  const [language, setLanguage] = useState(draft.language);
  const [day, setDay] = useState(draft.day);
  const [time, setTime] = useState(draft.arrive_at);
  const [occasion, setOccasion] = useState((plan.occasion ?? "").slice(0, MAX_OCCASION));
  const [people, setPeople] = useState(plan.people ? String(plan.people) : "");

  const helper = helpers.find((h) => h.id === helperId);
  const ready = helper && day && time;
  const details: Draft = {
    helper_id: helperId,
    language,
    day,
    arrive_at: time,
    occasion: occasion.trim() || null,
    people: people ? Number(people) : null,
  };

  return (
    <>
      <h1>Is this right?</h1>
      <p className="lead">Change anything. I only call after you say so.</p>
      {plan.questions.length > 0 && (
        <ul className="notes ask-you">
          {plan.questions.map((question) => (
            <li key={question}>{question}</li>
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
        <label>
          Who
          <select
            value={helperId}
            onChange={(event) => {
              const chosen = helpers.find((h) => h.id === event.target.value);
              setHelperId(event.target.value);
              // Everyone starts with their own language, unless one was picked for this request.
              setLanguage(chosen ? (speaks ?? chosen.language) : "");
            }}
            required
          >
            <option value="" disabled>
              Choose a helper
            </option>
            {helpers.map((h) => (
              <option key={h.id} value={h.id}>
                {h.name}, {h.role}
              </option>
            ))}
          </select>
        </label>
        <label>
          Speaks
          <select
            value={language}
            onChange={(event) => setLanguage(event.target.value)}
            disabled={!helper}
            required
          >
            {!helper && <option value="">Choose a helper first</option>}
            {LANGUAGES.map((name) => (
              <option key={name}>{name}</option>
            ))}
          </select>
        </label>
        <label>
          Day
          <input
            type="date"
            value={day}
            min={dayFromToday(0)}
            max={dayFromToday(7)}
            onChange={(event) => setDay(event.target.value)}
            required
          />
        </label>
        <label>
          Time
          <input
            type="time"
            value={time}
            onChange={(event) => setTime(event.target.value)}
            required
          />
        </label>
        <label>
          What for
          <input
            value={occasion}
            maxLength={MAX_OCCASION}
            placeholder="Optional"
            onChange={(event) => setOccasion(event.target.value)}
          />
        </label>
        <label>
          People
          <input
            type="number"
            min={1}
            max={500}
            value={people}
            placeholder="Optional"
            onChange={(event) => setPeople(event.target.value)}
          />
        </label>
        <button type="submit" className="main wide" disabled={busy || !ready} aria-busy={busy}>
          {helper
            ? `${busy ? "Calling" : "Call"} ${helper.name} in ${language}`
            : "Choose who to call"}
        </button>
      </form>
      {plan.assumptions.length > 0 && (
        <ul className="notes">
          {plan.assumptions.map((assumption) => (
            <li key={assumption}>{assumption}</li>
          ))}
        </ul>
      )}
      <div className="row">
        {onBack ? (
          <button type="button" className="quiet" disabled={busy} onClick={() => onBack(details)}>
            Back to the house
          </button>
        ) : (
          <button type="button" className="quiet" onClick={onStartAgain}>
            Start over
          </button>
        )}
        {plan.saved && <span className="tag">Saved answer, Sarvam was not reachable</span>}
      </div>
    </>
  );
}
