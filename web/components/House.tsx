import { type Talk, useTalk } from "@/lib/talk";
import { isDone, type Job, readyToCall, whoFor } from "@/lib/useHouse";
import { keepTimes } from "@/lib/words";

import { Face } from "./Face";

interface Props {
  jobs: Job[];
  notes: string[];
  busy: boolean;
  /** Who we are starting a call to. */
  calling: number | null;
  onCall: (index: number) => void;
  onOpen: (index: number) => void;
  onStartAgain: () => void;
}

/** The headline and the line under it. Only a confirmed call counts, whatever the others said. */
export function howFar(jobs: Job[], t: Talk): [string, string] {
  if (!jobs.some((job) => job.task)) return [t.house.title, t.house.lead(jobs.length)];
  const done = jobs.filter(isDone).length;
  if (done === jobs.length) return [t.house.ready(jobs.length), ""];
  const open = jobs
    .filter((job) => !isDone(job))
    .map((job) => (job.plan.helper ?? whoFor(job))?.name ?? t.house.someone);
  return [t.house.count(done, jobs.length), t.house.open([...new Set(open)])];
}

interface PersonProps {
  job: Job;
  busy: boolean;
  calling: boolean;
  onCall: () => void;
  onOpen: () => void;
}

function Person({ job, busy, calling, onCall, onOpen }: PersonProps) {
  const t = useTalk();
  const { plan, task } = job;
  const helper = whoFor(job);
  const day = task?.day ?? plan.day ?? undefined;
  const time = task?.arrive_at ?? plan.arrive_at ?? undefined;
  const over = task?.status === "cancelled" || task?.status === "failed";
  const name = helper ? t.name(helper.name) : t.house.who;
  const ready = readyToCall(plan);
  const done = isDone(job);
  // The rest of the confirmed headline is already in this row.
  const status = done ? [t.home.confirmed] : task ? [t.headline(task)] : plan.questions.map(t.say);
  const [label, look] = done
    ? [t.house.see, "quiet"]
    : task
      ? over
        ? [t.house.again, "second"]
        : [t.house.decide, "main"]
      : ready
        ? [t.house.change, "quiet"]
        : [t.house.fill, "second"];
  const what = t.what(plan.occasion, plan.people);

  return (
    <li data-state={done ? "done" : "open"}>
      <Face helper={helper} sure={done} live={calling} />
      <div>
        <h2>{name}</h2>
        {helper && <small>{t.job(helper)}</small>}
        {(day || time) && <p className="when">{t.when({ day, time })}</p>}
        {what && <p>{what}</p>}
        {status.map((line) => (
          <p key={line} className="status">
            {keepTimes(line)}
          </p>
        ))}
      </div>
      <div className="do">
        {!task && ready && helper && (
          <button
            type="button"
            className="main"
            aria-label={calling ? t.call.calling(helper.name) : t.house.call(helper.name)}
            disabled={busy}
            aria-busy={calling}
            onClick={onCall}
          >
            {calling ? t.house.calling : t.home.call}
          </button>
        )}
        <button
          type="button"
          className={look}
          aria-label={`${label}, ${name}`}
          disabled={busy}
          onClick={onOpen}
        >
          {label}
        </button>
      </div>
    </li>
  );
}

export function House(props: Props) {
  const { jobs, notes, busy, calling, onCall, onOpen, onStartAgain } = props;
  const t = useTalk();
  const ready = jobs.every(isDone);
  const [headline, more] = howFar(jobs, t);
  return (
    <>
      <h1 aria-live="polite">{headline}</h1>
      {more && <p className="lead">{more}</p>}
      {notes.length > 0 && !ready && (
        <ul className="notes ask-you">
          {notes.map((note) => (
            <li key={note}>{t.say(note)}</li>
          ))}
        </ul>
      )}
      <ul className="card people">
        {jobs.map((job, index) => (
          <Person
            // The list never changes its order, and one helper can be in it twice.
            key={index}
            job={job}
            busy={busy}
            calling={calling === index}
            onCall={() => onCall(index)}
            onOpen={() => onOpen(index)}
          />
        ))}
      </ul>
      <div className="actions">
        <button type="button" className={ready ? "main" : "quiet"} onClick={onStartAgain}>
          {ready ? t.house.next : t.startOver}
        </button>
        {jobs.some((job) => job.plan.saved) && <span className="tag">{t.saved}</span>}
      </div>
    </>
  );
}
