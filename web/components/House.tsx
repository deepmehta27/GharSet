import { isDone, type Job, readyToCall, whoFor } from "@/lib/useHouse";
import { capital, keepTimes, listNames, sayDay, sayTime, title } from "@/lib/words";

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

/** "3 of 3 confirmed" never breaks over two lines. */
const keepCount = (text: string) => text.replace(/(\d) of (\d) c/, "$1\u00a0of\u00a0$2\u00a0c");

/** The headline and the line under it. Only a confirmed call counts, whatever the others said. */
export function howFar(jobs: Job[]): [string, string] {
  if (!jobs.some((job) => job.task)) {
    return ["Is this right?", `${jobs.length} calls, one at a time. I only call after you tap.`];
  }
  const done = jobs.filter(isDone).length;
  const count = `${done} of ${jobs.length} confirmed.`;
  if (done === jobs.length) return [`House ready. ${count}`, ""];
  const open = jobs
    .filter((job) => !isDone(job))
    .map((job) => (job.plan.helper ?? whoFor(job))?.name ?? "someone");
  const names = [...new Set(open)];
  return [count, `${capital(listNames(names))} ${names.length > 1 ? "are" : "is"} still open.`];
}

interface PersonProps {
  job: Job;
  busy: boolean;
  calling: boolean;
  onCall: () => void;
  onOpen: () => void;
}

function Person({ job, busy, calling, onCall, onOpen }: PersonProps) {
  const { plan, task } = job;
  const helper = whoFor(job);
  const day = task?.day ?? plan.day;
  const time = task?.arrive_at ?? plan.arrive_at;
  const when = [day && sayDay(day), time && sayTime(time)].filter(Boolean).join(", ");
  const over = task?.status === "cancelled" || task?.status === "failed";
  const name = helper?.name ?? "Who?";
  const ready = readyToCall(plan);
  const done = isDone(job);
  // The rest of the confirmed headline is already in this row.
  const status = done ? ["Confirmed"] : task ? [task.headline] : plan.questions;
  const [label, look] = done
    ? ["See the call", "quiet"]
    : task
      ? over
        ? ["Plan again", "second"]
        : ["Decide", "main"]
      : ready
        ? ["Change", "quiet"]
        : ["Fill it in", "second"];

  return (
    <li data-state={done ? "done" : "open"}>
      <div>
        <h2>{name}</h2>
        {helper && (
          <small>
            {capital(helper.role)}, speaks {helper.language}
          </small>
        )}
        {when && <p className="when">{keepTimes(when)}</p>}
        {helper && plan.occasion && <p>{title(plan.occasion, plan.people, helper)}</p>}
        {status.map((line) => (
          <p key={line} className="status">
            {keepTimes(line)}
          </p>
        ))}
      </div>
      <div className="do">
        {!task && ready && (
          <button
            type="button"
            className="main"
            disabled={busy}
            aria-busy={calling}
            onClick={onCall}
          >
            {calling ? "Calling" : "Call"} {name}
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
  const ready = jobs.every(isDone);
  const [headline, more] = howFar(jobs);
  return (
    <>
      <h1 aria-live="polite">{keepCount(headline)}</h1>
      {more && <p className="lead">{more}</p>}
      {notes.length > 0 && !ready && (
        <ul className="notes ask-you">
          {notes.map((note) => (
            <li key={note}>{note}</li>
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
          {ready ? "Plan something else" : "Start over"}
        </button>
        {jobs.some((job) => job.plan.saved) && (
          <span className="tag">Saved answer, Sarvam was not reachable</span>
        )}
      </div>
    </>
  );
}
