"use client";

import { useState } from "react";

import type { Helper, Plan, Task, TaskDetails } from "./api";
import { useFlow } from "./useFlow";
import { useBoard } from "./useBoard";
import { useListener } from "./useListener";
import { dayFromToday } from "./words";

/** One helper's part of the request. */
export interface Job {
  plan: Plan;
  /** The calls we made for it, if any. */
  task: Task | null;
}

/** What is in the form. Boxes that are still empty are "". */
export type Draft = TaskDetails;

export const isDone = (job: Job) => job.task?.status === "confirmed";

/** Who this is about now. After a no that can be the backup. */
export const whoFor = ({ plan, task }: Job): Helper | null => task?.helper ?? plan.helper;

export const draftOf = (plan: Plan): Draft => ({
  helper_id: plan.helper?.id ?? "",
  language: plan.helper?.language ?? "",
  day: plan.day ?? "",
  arrive_at: plan.arrive_at?.slice(0, 5) ?? "",
  occasion: plan.occasion,
  people: plan.people,
});

/** Everything we need before we can call, or null if something still has to be asked. */
export function readyToCall(plan: Plan): TaskDetails | null {
  const draft = draftOf(plan);
  const complete = draft.helper_id && draft.day && draft.arrive_at;
  return complete && !plan.questions.length ? draft : null;
}

/** The plan as the user changed it. What they filled in is no longer a question. */
function changed(plan: Plan, draft: Draft, helpers: Helper[]): Plan {
  const before = draftOf(plan);
  if (JSON.stringify(draft) === JSON.stringify(before)) return plan;
  const helper = helpers.find((item) => item.id === draft.helper_id);
  const sameTime = draft.day === before.day && draft.arrive_at === before.arrive_at;
  const questions = [
    !helper && "Who should I call?",
    !draft.day && "Which day should they come?",
    !draft.arrive_at && "What time should they come?",
    // Only another day or time helps against this one.
    ...plan.questions.filter((question) => sameTime && question.startsWith("That time")),
  ];
  return {
    ...plan,
    helper: helper ? { ...helper, language: draft.language } : null,
    day: draft.day || null,
    arrive_at: draft.arrive_at || null,
    occasion: draft.occasion,
    people: draft.people,
    questions: questions.filter((question) => question !== false),
    assumptions: [],
  };
}

/**
 * Everyone from one request. One helper is open at a time, and `useFlow` does the calling, so
 * every call still needs its own tap and there is never more than one.
 */
export function useHouse(screen = "English") {
  const flow = useFlow();
  const listener = useListener(flow.task, flow.quiet, screen);
  const board = useBoard(flow.task);
  const [saved, setJobs] = useState<Job[]>([]);
  const [notes, setNotes] = useState<string[]>([]);
  const [open, setOpen] = useState<number | null>(null);
  // The language that was picked for this request. Also for a helper we still have to ask about.
  const [speaks, setSpeaks] = useState<string>();
  // The request, in their own words.
  const [said, setSaid] = useState("");

  // The open helper's calls are in the flow. We write them down when we go back to the list.
  const jobs = saved.map((job, index) =>
    index === open && flow.task ? { ...job, task: flow.task } : job,
  );
  const isHouse = jobs.length > 1;
  // Who is about to be called, straight from the list, until we hear back.
  const calling = flow.busy && !flow.task && !flow.plan ? open : null;

  /** Without `picked`, every helper is called in the language from their own details. */
  const ask = (text: string, picked?: string) =>
    flow.ask(text, (plans) => {
      const asked = plans.jobs.map((plan) =>
        picked && plan.helper ? { ...plan, helper: { ...plan.helper, language: picked } } : plan,
      );
      setSpeaks(picked);
      setSaid(text);
      const only = asked.length === 1;
      setJobs(asked.map((plan) => ({ plan, task: null })));
      setNotes(plans.notes);
      listener.typed(plans.language);
      setOpen(only ? 0 : null);
      const [first] = asked;
      if (only) flow.open({ ...first, assumptions: [...first.assumptions, ...plans.notes] });
    });

  /** Straight from the list of helpers. Only the time is missing, and no model is needed for that. */
  function pick(helper: Helper) {
    const plan: Plan = {
      helper,
      day: board[helper.id]?.day ?? dayFromToday(1),
      arrive_at: null,
      occasion: null,
      people: null,
      assumptions: [],
      questions: ["What time should they come?"],
      saved: false,
    };
    setJobs([{ plan, task: null }]);
    setNotes([]);
    setSpeaks(undefined);
    setSaid("");
    setOpen(0);
    flow.open(plan);
  }

  /** Show the calls we made for this helper, or the plan if there is nothing to decide. */
  function show(index: number) {
    const { plan, task } = jobs[index];
    const over = task?.status === "cancelled" || task?.status === "failed";
    setOpen(index);
    flow.open(plan, over ? null : task);
  }

  /** The user's yes to one call, straight from the list. */
  function call(index: number) {
    const details = readyToCall(jobs[index].plan);
    if (!details || flow.busy || jobs[index].task) return;
    setOpen(index);
    void flow.approve(details);
  }

  /** Write down what the user changed in the form. Then the calls for the old plan are history. */
  function keep(draft?: Draft) {
    setJobs(
      jobs.map((job, index) => {
        if (index !== open || !draft) return job;
        const plan = changed(job.plan, draft, flow.helpers);
        return plan === job.plan ? job : { plan, task: null };
      }),
    );
  }

  /** The user's yes to one call, from the form. */
  function approve(details: TaskDetails) {
    if (flow.busy) return;
    keep(details);
    void flow.approve(details);
  }

  /** Back to the list. What was changed in the form stays, and nothing is called or stopped. */
  function back(draft?: Draft) {
    if (!isHouse || !flow.close()) return;
    keep(draft);
    setOpen(null);
  }

  /** Leaves the whole request and stops everything that is still open. */
  function startAgain() {
    flow.startAgain();
    jobs.forEach((job, index) => {
      if (job.task && !(index === open && flow.task)) void flow.abandon(job.task);
    });
    setJobs([]);
    setNotes([]);
    setOpen(null);
  }

  return {
    ...flow,
    listener,
    board,
    jobs,
    notes,
    isHouse,
    calling,
    speaks,
    said,
    ask,
    pick,
    show,
    call,
    approve,
    back,
    startAgain,
  };
}
