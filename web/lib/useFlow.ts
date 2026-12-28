"use client";

import { useEffect, useRef, useState } from "react";

import {
  type Action,
  askHowItWent,
  type Call,
  createTask,
  getHelpers,
  type Helper,
  loadMeaning,
  loadVoice,
  makePlans,
  OFFLINE,
  type Plan,
  type Plans,
  playHelper,
  pressButton,
  Problem,
  readTask,
  type Task,
  type TaskDetails,
} from "./api";
import type { CallMoment } from "./scene";
import { sound } from "./sound";

const RINGING_MS = 1500;
// If a voice isn't here by then, we go on without it.
const LONGEST_WAIT_MS = 6000;
const LOOK_AGAIN_MS = 2000;
const WAKING_MS = 3000;
const WAKING_TRIES = 10;
// Longer than the backend ever judges (JUDGE_SECONDS there). If the backend stopped halfway, it
// gives the reply back much sooner and we stop looking.
const LOOKS = 40;
/** How often we ask if a real call is over. */
const ASK_AGAIN_MS = 1000;
/** The task of the real call that is going on, so we find it again after a reload. */
const REAL_CALL = "gharset.realcall";

export const canStop = (task: Task) => task.options.some((option) => option.action === "stop");
const wait = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));
/** Like crypto.randomUUID, which browsers only have on https and localhost. */
const newId = () =>
  Array.from(crypto.getRandomValues(new Uint8Array(16)), (byte) =>
    byte.toString(16).padStart(2, "0"),
  ).join("");
/** The last call, if a real phone rang and we don't know yet how it went. */
const realCallOf = (task: Task) => {
  const call = task.calls.at(-1);
  return call && !call.simulated && !call.ended_at ? call : undefined;
};
function remembered(): string | null {
  try {
    return localStorage.getItem(REAL_CALL);
  } catch {
    return null;
  }
}
function remember(id: string) {
  try {
    localStorage.setItem(REAL_CALL, id);
  } catch {
    // Storage is off. Then a reload loses sight of the call, but the backend still hears it.
  }
}
function forget(id: string) {
  // It may be about a newer call by now.
  if (remembered() === id) localStorage.removeItem(REAL_CALL);
}
const isMissing = (problem: unknown) => problem instanceof Problem && problem.status === 404;
/** The request may have worked, but the answer never came back. */
const isLost = (problem: unknown) =>
  problem instanceof Problem && (!problem.status || problem.status >= 502);
/** Phones drop a connection for a moment, for example when you switch apps. By then it is back. */
const TAP_AGAIN_MS = 1000;

/** Stop a task, even if it moved on since we last looked. */
async function stopTask(task: Task): Promise<Task> {
  try {
    return await pressButton(task, "stop");
  } catch {
    const now = await readTask(task.id);
    return canStop(now) ? pressButton(now, "stop") : now;
  }
}

/** The backend may still be judging this reply. Look again until it has an answer. */
async function judged(task: Task, callId: string): Promise<Task> {
  for (let look = 0; look < LOOKS; look++) {
    const call = task.calls.find((item) => item.id === callId);
    if (!call || call.ended_at || call.reply === null) break;
    await wait(LOOK_AGAIN_MS);
    task = await readTask(task.id);
  }
  return task;
}

const notStopped = (name: string) =>
  `I couldn't stop the call to ${name}. Please check your internet.`;
const saidYes = (name: string) =>
  `${name} had already said yes. Please tell them if you don't need them.`;

/**
 * Everything that happens for one helper, between the plan and "sorted".
 *
 * Every step belongs to one visit. "Start over" begins a new visit, so an answer that comes in
 * late can't bring the old task back, and a call that was about to start is stopped.
 */
export function useFlow() {
  const [helpers, setHelpers] = useState<Helper[]>([]);
  const [plan, setPlan] = useState<Plan | null>(null);
  const [task, setTask] = useState<Task | null>(null);
  const [moment, setMoment] = useState<CallMoment>("ringing");
  // The scripted answer while it is being spoken. The verdict comes right after.
  const [saying, setSaying] = useState<Call | null>(null);
  // The call in which the caller has finished asking, so now the helper can talk.
  const [asked, setAsked] = useState<string>();
  const [quiet, setQuiet] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  // Something about a task the user already left. It stays until they close it.
  const [note, setNote] = useState("");
  const visit = useRef(0);
  const shown = useRef<Task | null>(null);
  // The approval we sent last. Until we hear back, that task may already be calling someone.
  const sent = useRef<{ id: string; plan: string; name: string } | null>(null);

  // The visit that is busy now. Two taps in one moment both still see the old `busy`.
  const running = useRef<number>(undefined);
  const quietNow = useRef(false);
  /** Is this page still open? */
  const here = useRef(true);
  /** The real calls we keep asking about, by their id. */
  const following = useRef(new Set<string>());

  const callId = task?.status === "calling" ? task.calls.at(-1)?.id : undefined;

  // The first visitor after a quiet time also wakes up the server, and until then this can fail.
  useEffect(() => {
    let over = false;
    void (async () => {
      for (let tries = 0; tries < WAKING_TRIES && !over; tries++) {
        const list = await getHelpers().catch(() => null);
        if (over) return;
        if (list) return setHelpers(list);
        await wait(WAKING_MS);
      }
    })();
    return () => void (over = true);
  }, []);

  // Let the phone ring for a moment before they pick up. Meanwhile we fetch the caller's voice.
  useEffect(() => {
    const now = shown.current;
    const call = now?.calls.find((item) => item.id === callId);
    if (!now || !call?.simulated) return;
    let over = false;
    setMoment("ringing");
    const voice = speak(now, call, "question");
    if (!quietNow.current) sound.ring();
    void Promise.all([wait(RINGING_MS), voice]).then(async ([, spoken]) => {
      if (over) return;
      sound.hush();
      setMoment((before) => (before === "ringing" ? "talking" : before));
      if (spoken && !quietNow.current) await sound.play(spoken);
      if (!over) setAsked(callId);
    });
    return () => {
      over = true;
      sound.hush();
    };
  }, [callId]);

  // In a real call the phone does the talking.
  const realCallId = task ? realCallOf(task)?.id : undefined;
  useEffect(() => {
    const now = shown.current;
    const call = now && realCallOf(now);
    if (!now || !call) return;
    setMoment("talking");
    void follow(now, call);
  }, [realCallId]);

  // The page was closed or loaded again during a real call. Show it again, or how it went.
  useEffect(() => {
    here.current = true;
    const id = remembered();
    if (id) void find(id);
    return () => void (here.current = false);
  }, []);

  async function find(id: string) {
    let found: Task;
    try {
      found = await readTask(id);
    } catch (problem) {
      if (isMissing(problem)) forget(id);
      return;
    }
    // They were quicker than us and already do something else.
    const free = !shown.current && running.current === undefined;
    if (!here.current) return;
    if (free && found.status !== "cancelled") open(null, found);
    const call = realCallOf(found);
    if (call) return void follow(found, call);
    forget(id);
    if (!shown.current) tellIfYes(found);
  }

  /**
   * We only ask how a real call went, until it is over. Also after "stop" and "start over", because
   * we can't hang up and they may still say yes.
   */
  async function follow(old: Task, call: Call) {
    if (following.current.has(call.id)) return;
    following.current.add(call.id);
    remember(old.id);
    const isShown = () => shown.current?.id === old.id;
    let complained = false;
    while (true) {
      await wait(ASK_AGAIN_MS);
      if (!here.current) break;
      try {
        const next = await askHowItWent(old, call);
        if (!here.current) break;
        const last = next.calls.find((item) => item.id === call.id);
        if (isShown()) {
          if (complained) setError("");
          setMoment(last?.reply ? "thinking" : "talking");
          show(next);
        }
        complained = false;
        if (!last || last.ended_at) {
          forget(old.id);
          if (!isShown()) tellIfYes(next);
          break;
        }
      } catch (problem) {
        const { status, message } = problem as Problem;
        // The call goes on without us, so a lost answer is nothing to worry about.
        if (status && here.current && isShown()) {
          complained = true;
          setError(message);
        }
        // The task is gone, or this server makes no real calls any more.
        if (status === 404 || status === 409) {
          forget(old.id);
          break;
        }
      }
    }
    following.current.delete(call.id);
  }

  /** About a task that isn't on the screen any more. */
  function tellIfYes(old: Task) {
    const call = old.calls.at(-1);
    if (call?.verdict?.outcome === "confirmed") setNote(saidYes(call.helper.name));
  }

  /**
   * Nothing if the sound is off, or if the voice can't be loaded or takes too long. The words
   * are on the screen too, so a voice never holds up the call or the verdict.
   */
  async function speak(task: Task, call: Call, line: "question" | "reply") {
    if (quietNow.current || !sound.ready()) return;
    return Promise.race([
      loadVoice(task, call, line).catch(() => undefined),
      wait(LONGEST_WAIT_MS).then(() => undefined),
    ]);
  }

  function toggleSound() {
    quietNow.current = !quietNow.current;
    sound.mute(quietNow.current);
    sound.unlock();
    setQuiet(quietNow.current);
  }

  async function run(work: (gone: () => boolean) => Promise<void>) {
    if (running.current === visit.current) return;
    sound.unlock();
    const mine = (running.current = visit.current);
    const gone = () => visit.current !== mine;
    setBusy(true);
    setError("");
    try {
      await work(gone);
    } catch (problem) {
      if (!gone()) setError((problem as Error).message);
    } finally {
      if (!gone()) {
        running.current = undefined;
        setBusy(false);
      }
    }
  }

  /** Never go back to an older version of the same task. */
  function show(next: Task) {
    const now = shown.current;
    if (now?.id === next.id && now.version > next.version) return;
    shown.current = next;
    setTask(next);
  }

  async function abandon(old: Task) {
    const call = realCallOf(old);
    if (call) void follow(old, call);
    if (!canStop(old)) return;
    try {
      const stopped = await stopTask(old);
      // The phone still rings, and the user has to know.
      if (!old.simulated && old.status === "calling") setNote(stopped.headline);
    } catch (problem) {
      if (!isMissing(problem)) setNote(notStopped(old.helper.name));
    }
  }

  /** The same, for a task we never got an answer about. It may not even exist. */
  async function abandonUnseen({ id, name }: { id: string; name: string }) {
    try {
      await abandon(await readTask(id));
    } catch (problem) {
      if (!isMissing(problem)) setNote(notStopped(name));
    }
  }

  const ask = (text: string, onPlans: (plans: Plans) => void) =>
    run(async (gone) => {
      const [plans, list] = await Promise.all([
        makePlans(text),
        helpers.length ? helpers : getHelpers(),
      ]);
      if (gone()) return;
      setHelpers(list);
      onPlans(plans);
    });

  // The verdict is there first, and what they said in our language a moment later.
  const due = task?.calls.find((call) => call.meaning_due)?.id;
  useEffect(() => {
    if (shown.current && due) void explain(shown.current, due);
  }, [task?.id, due]);

  async function explain(old: Task, id: string) {
    const next = await loadMeaning(old, id).catch(() => null);
    const now = shown.current;
    if (now?.id !== old.id) return;
    const { reply_en, translated, reply_hi, translated_hi } =
      next?.calls.find((call) => call.id === id) ?? {};
    // Only this. The task may have moved on, and then `next` is an old one.
    shown.current = {
      ...now,
      calls: now.calls.map((call) => {
        if (call.id !== id) return call;
        const english = reply_en ? { reply_en, translated: !!translated } : {};
        const hindi = reply_hi ? { reply_hi, translated_hi } : {};
        return { ...call, ...english, ...hindi, meaning_due: false };
      }),
    };
    setTask(shown.current);
  }

  /** Look at one plan, or at the calls that were already made for it. */
  function open(next: Plan | null, calls: Task | null = null) {
    shown.current = calls;
    setTask(calls);
    setPlan(next);
    setError("");
  }

  /**
   * Leave this helper for another one. Nothing is stopped and nothing is called. Not possible
   * while a call is on or a button is still being handled.
   */
  function close(): boolean {
    // After "stop" we may still be waiting for a late answer to the last reply.
    const over = task?.status === "cancelled";
    if (callId || (busy && !over)) return false;
    visit.current++;
    setSaying(null);
    setBusy(false);
    open(null);
    return true;
  }

  const approve = (details: TaskDetails) =>
    run(async (gone) => {
      const plan = JSON.stringify(details);
      const before = sent.current;
      if (before && before.plan !== plan) {
        // The plan changed after an answer got lost. Make sure the old one isn't calling anyone.
        const old = await readTask(before.id).catch((problem) => {
          if (!isMissing(problem)) throw problem;
        });
        if (old && canStop(old)) await stopTask(old);
        sent.current = null;
        if (gone()) return;
      }
      const name = helpers.find((helper) => helper.id === details.helper_id)?.name ?? "your helper";
      const mine = (sent.current ??= { id: newId(), plan, name });
      try {
        let next = await createTask(mine.id, details);
        // If only the answer got lost last time, it is calling already.
        if (!gone() && next.status === "awaiting_approval") next = await pressButton(next, "call");
        if (gone()) return abandon(next);
        show(next);
      } catch (problem) {
        if (gone()) return abandonUnseen(mine);
        const now = isLost(problem) ? await readTask(mine.id).catch(() => null) : null;
        if (gone()) return abandonUnseen(mine);
        if (!now || now.status === "awaiting_approval") throw problem;
        show(now);
      }
      sent.current = null;
    });

  const press = (action: Action) =>
    run(async (gone) => {
      if (!task) return;
      sound.hush();
      let again = false;
      try {
        const next = await pressButton(task, action).catch(async (problem) => {
          if ((problem as Problem).message !== OFFLINE || gone()) throw problem;
          // The tap carries the version, so if the first one did arrive this one changes nothing.
          again = true;
          await wait(TAP_AGAIN_MS);
          // They may have left in the meantime. Then nobody may be called.
          if (gone()) throw problem;
          return pressButton(task, action);
        });
        if (gone()) return abandon(next);
        show(next);
      } catch (problem) {
        // Maybe it moved on in another tab. Show what is true now.
        const now = await readTask(task.id);
        if (gone()) return abandon(now);
        show(now);
        // It did work, only the answer got lost, or our second tap found the first one done.
        if ((isLost(problem) || again) && now.version > task.version) return;
        throw problem;
      }
    });

  const answer = (reply: { reply?: string; result?: string }) =>
    run(async (gone) => {
      const call = task?.calls.at(-1);
      if (!task || !call) return;
      sound.hush();
      setMoment("thinking");
      let problem = new Error("That took too long. Please try again.");
      try {
        const next = await playHelper(task, call, reply).catch((reason: Error) => {
          problem = reason;
          return readTask(task.id);
        });
        // Keep looking even if the user has left. The helper may have said yes.
        const now = await judged(next, call.id);
        const done = now.calls.find((item) => item.id === call.id);
        // First we hear the scripted answer, then we see if it was a yes.
        const spoken = done?.ended_at && done.reply && !reply.reply && !gone();
        const voice = spoken ? await speak(now, done, "reply") : undefined;
        if (done && voice && !gone()) {
          setSaying(done);
          setMoment("talking");
          await sound.play(voice);
          setSaying(null);
        }
        if (!gone()) show(now);
        else if (done?.verdict?.outcome === "confirmed") setNote(saidYes(call.helper.name));
        if (done?.ended_at) return;
      } catch (reason) {
        problem = reason as Error;
      }
      // They left or stopped the call, so there is nothing to try again.
      if (gone() || shown.current?.status !== "calling") return;
      setMoment("talking");
      throw problem;
    });

  /** Works at any moment, also while a reply is being judged. */
  async function stop() {
    if (!task) return;
    sound.hush();
    const mine = visit.current;
    try {
      const stopped = await stopTask(task);
      if (visit.current !== mine) return;
      setError("");
      show(stopped);
    } catch (problem) {
      if (visit.current === mine) setError((problem as Error).message);
    }
  }

  function startAgain() {
    visit.current++;
    sound.hush();
    setSaying(null);
    // While we are busy, the step that is running cleans up after itself.
    const unseen = !task && !busy ? sent.current : null;
    shown.current = null;
    sent.current = null;
    setTask(null);
    setPlan(null);
    setError("");
    setBusy(false);
    if (task) void abandon(task);
    if (unseen) void abandonUnseen(unseen);
  }

  return {
    helpers,
    plan,
    task,
    callId,
    moment,
    // With the sound off, the microphone doesn't open by itself either.
    yourTurn: !!callId && asked === callId && moment === "talking" && !busy && !quiet,
    saying,
    quiet,
    toggleSound,
    busy,
    error,
    note,
    closeNote: () => setNote(""),
    ask,
    open,
    close,
    abandon,
    approve,
    press,
    answer,
    stop,
    startAgain,
  };
}
