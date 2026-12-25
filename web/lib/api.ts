/** Everything the app asks the backend for. The types match the backend's models. */

export interface Helper {
  id: string;
  name: string;
  role: string;
  language: string;
  backup_order: number;
}

export interface Plan {
  helper: Helper | null;
  day: string | null;
  arrive_at: string | null;
  occasion: string | null;
  people: number | null;
  assumptions: string[];
  questions: string[];
  saved: boolean;
}

export type Outcome = "confirmed" | "declined" | "unclear" | "counter_offer";

export interface Verdict {
  outcome: Outcome;
  reason: string;
  checks: { name: string; passed: boolean; detail: string }[];
  asked_not_to_call: boolean;
  saved: boolean;
}

export interface Call {
  id: string;
  helper: Helper;
  attempt: number;
  simulated: boolean;
  planned_for: string;
  ended_at: string | null;
  question: string;
  question_en: string;
  reply: string | null;
  reply_en: string | null;
  result: "connected" | "no_answer" | "busy" | "failed" | null;
  verdict: Verdict | null;
}

export type Action = "call" | "call_again" | "call_backup" | "accept_offer" | "stop";

export interface Task {
  id: string;
  version: number;
  simulated: boolean;
  helper: Helper;
  day: string;
  arrive_at: string;
  occasion: string | null;
  people: number | null;
  status:
    | "awaiting_approval"
    | "calling"
    | "awaiting_backup_approval"
    | "needs_decision"
    | "confirmed"
    | "failed"
    | "cancelled";
  headline: string;
  options: { action: Action; label: string }[];
  calls: Call[];
}

export interface TaskDetails {
  helper_id: string;
  day: string;
  arrive_at: string;
  occasion: string | null;
  people: number | null;
}

/** Something went wrong. No status means the answer never reached us. */
export class Problem extends Error {
  constructor(
    message: string,
    readonly status?: number,
  ) {
    super(message);
  }
}

async function request<T>(path: string, body?: unknown): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`/api${path}`, {
      method: body === undefined ? "GET" : "POST",
      headers: { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new Problem("I can't reach GharSet. Check your internet and try again.");
  }
  const data = await response.json().catch(() => null);
  if (response.ok && data) return data as T;
  if (response.status === 422) throw new Problem("Something in there doesn't look right.", 422);
  const message = data?.error ?? "GharSet isn't answering right now. Please try again.";
  throw new Problem(message, response.status);
}

export const getHelpers = () => request<Helper[]>("/helpers");
export const makePlan = (text: string) => request<Plan>("/plan", { text });

/** We pick the id, so sending the same plan again can never start a second task. */
export const createTask = (id: string, details: TaskDetails) =>
  request<Task>("/tasks", { id, ...details });

export const readTask = (id: string) => request<Task>(`/tasks/${id}`);

/** `version` tells the backend what we were looking at, so a double tap can't call twice. */
export const pressButton = (task: Task, action: Action) =>
  request<Task>(`/tasks/${task.id}/actions`, { action, version: task.version });

/** Without a reply, the helper says their scripted line. */
export const playHelper = (task: Task, call: Call, answer: { reply?: string; result?: string }) =>
  request<Task>(`/tasks/${task.id}/calls/${call.id}/simulate`, answer);
