import type { Call, Helper, Outcome, Plan, Task, Verdict } from "@/lib/api";

export const SUNITA: Helper = {
  id: "h1",
  name: "Sunita",
  role: "cook",
  language: "Marathi",
  backup_order: 1,
};

export const PLAN: Plan = {
  helper: SUNITA,
  day: "2026-12-26",
  arrive_at: "18:00:00",
  occasion: "dinner",
  people: 4,
  assumptions: [],
  questions: [],
  saved: false,
};

export const DETAILS = {
  helper_id: "h1",
  language: "Marathi",
  day: "2026-12-26",
  arrive_at: "18:00",
  occasion: "dinner",
  people: 4,
};

export function verdict(outcome: Outcome, checks: [string, boolean, string][] = []): Verdict {
  return {
    outcome,
    reason: "",
    checks: checks.map(([name, passed, detail]) => ({ name, passed, detail })),
    asked_not_to_call: false,
    saved: false,
  };
}

export function call(changes: Partial<Call> = {}): Call {
  return {
    id: "c1",
    helper: SUNITA,
    attempt: 1,
    simulated: true,
    planned_for: "2026-12-26T18:00:00",
    ended_at: null,
    question: "नमस्कार Sunita.",
    question_en: "Hello Sunita.",
    reply: null,
    reply_en: null,
    translated: false,
    result: null,
    verdict: null,
    ...changes,
  };
}

export function task(changes: Partial<Task> = {}): Task {
  return {
    id: "t1",
    version: 1,
    simulated: true,
    helper: SUNITA,
    day: "2026-12-26",
    arrive_at: "18:00:00",
    occasion: "dinner",
    people: 4,
    status: "awaiting_approval",
    headline: "",
    options: [
      { action: "call", label: "Call Sunita" },
      { action: "stop", label: "Not now" },
    ],
    can_say_yes: false,
    calls: [],
    says: {},
    ...changes,
  };
}

export const calling = (changes: Partial<Call> = {}) =>
  task({
    version: 2,
    status: "calling",
    options: [{ action: "stop", label: "Stop the call" }],
    calls: [call(changes)],
  });

export const ASHA: Helper = { ...SUNITA, id: "real-asha", name: "Asha", language: "Hindi", real: true };

/** A real phone is ringing. */
export const realCall = (changes: Partial<Call> = {}) => ({
  ...calling({ helper: ASHA, simulated: false, ...changes }),
  simulated: false,
  helper: ASHA,
});

export const declined = () =>
  task({
    version: 3,
    status: "awaiting_backup_approval",
    options: [
      { action: "call_backup", label: "Call Rekha" },
      { action: "stop", label: "Stop here" },
    ],
    calls: [call({ reply: "Nahi", ended_at: "now", verdict: verdict("declined") })],
  });

export const stopped = () => task({ version: 9, status: "cancelled", options: [] });

type Reply = unknown | (() => unknown);

/** A backend that answers from a list, and can keep us waiting. */
export function fakeBackend(routes: Record<string, Reply>) {
  const sent: string[] = [];
  /** The id of every plan that was sent. */
  const ids: string[] = [];
  const fetch = async (path: string, init: RequestInit) => {
    const body = init.body ? JSON.parse(String(init.body)) : {};
    // The app picks the id. Here every task is called t1, so the tests stay readable.
    const plain = ids.reduce((text, id) => text.replace(id, "t1"), path.replace("/api", ""));
    const name = [plain, body.action ?? body.line].filter(Boolean).join(" ");
    sent.push(name);
    if (name === "/tasks") ids.push(body.id);
    if (!(name in routes)) throw new Error(`Unexpected request: ${name}`);
    const route = routes[name];
    const data = await (typeof route === "function" ? route() : route);
    if (data instanceof Response) return data;
    return Response.json(data);
  };
  return { sent, ids, routes, fetch };
}

export const problem = (status: number, error: string) => () => Response.json({ error }, { status });

/** The backend may have done it, but we never hear back. */
export const offline = () => {
  throw new TypeError("Failed to fetch");
};

/** A promise we finish by hand. */
export function later<T>() {
  let finish!: (value: T) => void;
  const promise = new Promise<T>((resolve) => (finish = resolve));
  return { finish, wait: () => promise };
}
