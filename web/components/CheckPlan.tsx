import { useState } from "react";

import type { Helper, Plan, TaskDetails } from "@/lib/api";
import { dayFromToday } from "@/lib/words";

const MAX_OCCASION = 60;

interface Props {
  plan: Plan;
  helpers: Helper[];
  busy: boolean;
  onApprove: (details: TaskDetails) => void;
  onBack: () => void;
}

export function CheckPlan({ plan, helpers, busy, onApprove, onBack }: Props) {
  const [helperId, setHelperId] = useState(plan.helper?.id ?? "");
  const [day, setDay] = useState(plan.day ?? "");
  const [time, setTime] = useState(plan.arrive_at?.slice(0, 5) ?? "");
  const [occasion, setOccasion] = useState((plan.occasion ?? "").slice(0, MAX_OCCASION));
  const [people, setPeople] = useState(plan.people ? String(plan.people) : "");

  const helper = helpers.find((h) => h.id === helperId);
  const ready = helper && day && time;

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
          if (!ready) return;
          onApprove({
            helper_id: helperId,
            day,
            arrive_at: time,
            occasion: occasion.trim() || null,
            people: people ? Number(people) : null,
          });
        }}
      >
        <label className="wide">
          Who
          <select value={helperId} onChange={(event) => setHelperId(event.target.value)} required>
            <option value="" disabled>
              Choose a helper
            </option>
            {helpers.map((h) => (
              <option key={h.id} value={h.id}>
                {h.name}, {h.role}, speaks {h.language}
              </option>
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
        <button type="submit" className="main wide" disabled={busy || !ready}>
          {helper ? `Call ${helper.name} in ${helper.language}` : "Choose who to call"}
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
        <button type="button" className="quiet" onClick={onBack}>
          Start over
        </button>
        {plan.saved && <span className="tag">Saved answer, Sarvam was not reachable</span>}
      </div>
    </>
  );
}
