import type { Task } from "@/lib/api";
import { useTalk } from "@/lib/talk";

import { Face } from "./Face";

interface Props {
  task: Task;
  onStop: () => void;
}

/** A real phone rings somewhere else. We can't hear that call or hang it up, only wait for the end. */
export function RealCall({ task, onStop }: Props) {
  const t = useTalk();
  const call = task.calls[task.calls.length - 1];
  const { name, language } = call.helper;
  return (
    <div className="caller">
      <Face helper={call.helper} big live />
      <p className="eyebrow">{`${t.call.real}. ${t.call.language(language)}`}</p>
      <h1>{t.call.calling(name)}</h1>
      <p className="spoken">{call.question}</p>
      <p className="lead">{t.call.meaning(call.question_en, call.planned_for)}</p>
      <p className="lead checking" role="status">
        {t.call.waiting}
        <span aria-hidden="true">
          <i />
          <i />
          <i />
        </span>
      </p>
      <button type="button" className="quiet" onClick={onStop}>
        {t.call.stopWaiting}
      </button>
    </div>
  );
}
