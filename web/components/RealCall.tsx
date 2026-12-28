import type { Task } from "@/lib/api";
import { useTalk } from "@/lib/talk";

import { Face } from "./Face";

interface Props {
  task: Task;
  onStop: () => void;
}

/** What we are doing, with three dots that move. */
function Busy({ children }: { children: string }) {
  return (
    <p className="lead checking" role="status">
      {children}
      <span aria-hidden="true">
        <i />
        <i />
        <i />
      </span>
    </p>
  );
}

/** A real phone rings somewhere else. We can't hear that call or hang it up, only wait for the end. */
export function RealCall({ task, onStop }: Props) {
  const t = useTalk();
  const call = task.calls[task.calls.length - 1];
  const { name, language } = call.helper;
  const stop = (
    <button type="button" className="quiet" onClick={onStop}>
      {t.call.stopWaiting}
    </button>
  );

  if (call.reply) {
    return (
      <div className="caller">
        <Face helper={call.helper} big />
        <p className="eyebrow">{t.call.said(name)}</p>
        <p className="spoken">{call.reply}</p>
        <Busy>{t.call.checking}</Busy>
        {stop}
      </div>
    );
  }

  return (
    <div className="caller">
      <Face helper={call.helper} big live />
      <p className="eyebrow">{`${t.call.real}. ${t.call.language(language)}`}</p>
      <h1>{t.call.calling(name)}</h1>
      <p className="spoken">{call.question}</p>
      <p className="lead">{t.call.meaning(call.question_en, call.planned_for)}</p>
      <Busy>{t.call.waiting}</Busy>
      {stop}
    </div>
  );
}
