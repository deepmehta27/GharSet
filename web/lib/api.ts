/** Everything the app asks the backend for. The types match the backend's models. */

export interface Helper {
  id: string;
  name: string;
  role: string;
  language: string;
  backup_order: number;
  /** A real person, whose phone really rings. */
  real?: boolean;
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

/** One request, with a plan for each helper in it. */
export interface Plans {
  jobs: Plan[];
  notes: string[];
  /** What the request was typed in. */
  language: string;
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
  /** Sarvam wrote `reply_en`. */
  translated: boolean;
  /** The same in Hindi. Not there on calls made before we added it. */
  reply_hi?: string | null;
  translated_hi?: boolean;
  /** Sarvam can still translate `reply`. The verdict didn't wait for that. */
  meaning_due?: boolean;
  /** "unknown" is only for a real call that we never heard back about. */
  result: "connected" | "no_answer" | "busy" | "failed" | "unknown" | null;
  verdict: Verdict | null;
}

export type Action =
  | "call"
  | "call_again"
  | "call_backup"
  | "accept_offer"
  | "accept_yes"
  | "stop";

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
  /** We asked them something, and a spoken yes presses the first button. */
  can_say_yes: boolean;
  /** That yes calls someone, and doesn't book them. Never for a real phone call. */
  yes_calls?: boolean;
  calls: Call[];
  /** How the last call went, in every language the user may speak. Empty during a call. */
  says: Record<string, string>;
}

export interface TaskDetails {
  helper_id: string;
  language: string;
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

/**
 * Only for requests that are safe to send twice. Phones drop connections, for example when you
 * switch between apps, and Safari then fails the request instead of sending it again.
 */
const TWICE = true;
/** By then the phone often has its connection back. Right away it would fail in the same way. */
const MOMENT_MS = 1000;

/**
 * For requests where the backend only has to look something up or write it down. Most take less
 * than a second. After this we stop waiting, or a button would stay busy for minutes.
 */
const QUICK_MS = 15_000;
const TOO_SLOW = "GharSet is taking too long. Please try again.";
/** The request never got an answer, and maybe it never arrived. */
export const OFFLINE = "I can't reach GharSet. Check your internet and try again.";

async function send(
  path: string,
  body?: unknown,
  twice = false,
  signal?: AbortSignal,
): Promise<Response> {
  // A recording or a photo.
  const file = body instanceof Blob;
  const ask = () =>
    fetch(`/api${path}`, {
      method: body === undefined ? "GET" : "POST",
      headers: { "Content-Type": file ? body.type : "application/json" },
      body: body === undefined || file ? body : JSON.stringify(body),
      signal,
    });
  let response: Response;
  try {
    response = await ask().catch(async (lost) => {
      if (!twice || signal?.aborted) throw lost;
      await new Promise((resolve) => setTimeout(resolve, MOMENT_MS));
      return ask();
    });
  } catch {
    if (signal?.aborted) throw new Problem(TOO_SLOW);
    throw new Problem(OFFLINE);
  }
  if (response.ok) return response;
  const data = await response.json().catch(() => null);
  if (response.status === 422) throw new Problem("Something in there doesn't look right.", 422);
  const message = data?.error ?? "GharSet isn't answering right now. Please try again.";
  throw new Problem(message, response.status);
}

async function request<T>(
  path: string,
  body?: unknown,
  twice = false,
  signal?: AbortSignal,
): Promise<T> {
  const response = await send(path, body, twice, signal);
  try {
    return (await response.json()) as T;
  } catch {
    // The answer started, but the rest never came.
    if (signal?.aborted) throw new Problem(TOO_SLOW);
    throw new Problem("GharSet isn't answering right now. Please try again.", response.status);
  }
}

/** The same, but it gives up in time. Both tries together get `QUICK_MS`. */
const quick = <T>(path: string, body?: unknown, twice = false) =>
  request<T>(path, body, twice, AbortSignal.timeout(QUICK_MS));

// Writing down a sentence takes about a second. This also leaves time to send it from a slow phone.
const HEARING_MS = 10_000;

/** Listening changes nothing, so if a recording gets lost or stuck on the way we send it again. */
async function hear<T>(path: string, recording: Blob): Promise<T> {
  const ask = () => request<T>(path, recording, false, AbortSignal.timeout(HEARING_MS));
  try {
    return await ask();
  } catch (problem) {
    // It did answer, only not with what we hoped for.
    if ((problem as Problem).status) throw problem;
    await new Promise((resolve) => setTimeout(resolve, MOMENT_MS));
    return ask();
  }
}

export const getHelpers = () => quick<Helper[]>("/helpers", undefined, TWICE);
export const makePlans = (text: string) => request<Plans>("/plans", { text }, TWICE);

/** We pick the id, so sending the same plan again can never start a second task. */
export const createTask = (id: string, details: TaskDetails) =>
  quick<Task>("/tasks", { id, ...details }, TWICE);

export const readTask = (id: string) => quick<Task>(`/tasks/${id}`, undefined, TWICE);

/** `version` tells the backend what we were looking at, so a double tap can't call twice. */
export const pressButton = (task: Task, action: Action) =>
  quick<Task>(`/tasks/${task.id}/actions`, { action, version: task.version });

/** Without a reply, the helper says their scripted line. */
export const playHelper = (task: Task, call: Call, answer: { reply?: string; result?: string }) =>
  request<Task>(`${callPath(task, call)}/simulate`, answer);

/** The same task, with what they said translated. That changes nothing else. */
export const loadMeaning = (task: Task, callId: string) =>
  request<Task>(`/tasks/${task.id}/calls/${callId}/meaning`, {});

/** Is this real call over, and what did they say? Asking doesn't change the call. */
export const askHowItWent = (task: Task, call: Call) =>
  quick<Task>(`${callPath(task, call)}/result`, {});

const callPath = (task: Task, call: Call) => `/tasks/${task.id}/calls/${call.id}`;

/** One line of the call, spoken. An MP3. */
export const loadVoice = async (task: Task, call: Call, line: "question" | "reply") =>
  (await send(`${callPath(task, call)}/voice`, { line }, TWICE)).arrayBuffer();

/** What `says` has in this language, spoken. An MP3. */
export const loadResult = async (id: string, language: string) =>
  (await send(`/tasks/${id}/voice`, { language }, TWICE)).arrayBuffer();

/** What they said while playing the helper. */
export const hearReply = async (task: Task, call: Call, recording: Blob) =>
  (await hear<{ text: string }>(`${callPath(task, call)}/listen`, recording)).text;

/** What they said to "Is that OK?", and if that was a plain yes. This doesn't change anything yet. */
export const hearAnswer = (task: Task, recording: Blob) =>
  hear<{ text: string; yes: boolean }>(`/tasks/${task.id}/listen`, recording);

/** Who should come, and when. Also in which language, if it is one we speak. */
export const hearRequest = (recording: Blob) =>
  hear<{ text: string; language: string | null }>("/listen", recording);

export interface PhotoList {
  text: string;
  /** What to look at, because the two readers don't agree. */
  doubts: string[];
}

// The backend gives up on a slow reader after 15 seconds.
const PHOTO_MS = 30_000;

/** What is on a photo of a handwritten list. Sent once, because every page costs money. */
export const readPhoto = (photo: Blob) =>
  request<PhotoList>("/photo", photo, false, AbortSignal.timeout(PHOTO_MS));
