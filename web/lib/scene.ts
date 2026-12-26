/** Turns the state of a task, or of the whole request, into what the house should look like. */
import type { Task } from "./api";
import type { Lights, Pose, Scene } from "./stage";
import { isDone, type Job, whoFor } from "./useHouse";
import { passed } from "./words";

export type CallMoment = "ringing" | "talking" | "thinking";
export type Tone = "plain" | "call" | "maybe" | "no" | "evening" | "day";

const whole = (pose: Pose) => ({ floor: pose, walls: pose, roof: pose });
const noLights: Lights = { cook: false, maid: false, driver: false };
const base = { sound: "ringing", lights: noLights, car: false, dark: false } as const;

/**
 * With one helper the house shows that call. With more, a real yes adds to the house and lights
 * that helper's own light, so it is only finished when everyone said yes.
 */
export function sceneFor(task: Task | null, moment: CallMoment, jobs: Job[] = []): Scene {
  if (jobs.length < 2) return sceneOfTask(task, moment);
  if (!task || task.status === "confirmed") return sceneOfHouse(jobs);
  const { car, lights } = sceneOfHouse(jobs);
  // During a call the bricks belong to that call. Only the car stands apart.
  return { ...sceneOfTask(task, moment), car, lights: { ...noLights, driver: lights.driver } };
}

function sceneOfHouse(jobs: Job[]): Scene {
  const done = jobs.filter(isDone);
  const roles = done.map((job) => (job.plan.helper ?? whoFor(job))?.role);
  const stands = (enough: boolean): Pose => (enough ? "set" : "loose");
  return {
    ...base,
    floor: stands(done.length > 0),
    walls: stands(done.length * 2 >= jobs.length),
    roof: stands(done.length === jobs.length),
    lights: {
      cook: roles.includes("cook"),
      maid: roles.includes("maid"),
      driver: roles.includes("driver"),
    },
    car: jobs.some((job) => whoFor(job)?.role === "driver"),
    dark: toneOfHouse(jobs) === "evening",
  };
}

function sceneOfTask(task: Task | null, moment: CallMoment): Scene {
  if (!task || task.status === "awaiting_approval") return { ...base, ...whole("loose") };
  if (task.status === "calling") return { ...base, ...whole("call"), sound: moment, dark: true };
  if (task.status === "confirmed") {
    const lights = { ...noLights, cook: true, maid: true };
    return { ...base, ...whole("set"), lights, dark: timeOfDay(task) === "evening" };
  }

  const verdict = task.calls.at(-1)?.verdict;
  if (!verdict) return { ...base, ...whole("loose") };
  if (verdict.outcome === "declined") return { ...base, ...whole("fallen") };
  const stands = (name: string): Pose => (passed(verdict, name) ? "set" : "loose");
  return {
    ...base,
    floor: stands("No contradiction"),
    walls: stands("Clear yes"),
    roof: verdict.outcome === "counter_offer" ? "aside" : stands("Same day and time"),
  };
}

function timeOfDay(task: Task): Tone {
  const hour = Number(task.arrive_at.split(":")[0]);
  return hour >= 17 || hour < 6 ? "evening" : "day";
}

/** It turns evening with the first yes for the evening, and stays that way. */
function toneOfHouse(jobs: Job[]): Tone {
  const times = jobs.flatMap((job) => (job.task && isDone(job) ? [timeOfDay(job.task)] : []));
  return times.includes("evening") ? "evening" : (times[0] ?? "plain");
}

export function toneFor(task: Task | null, jobs: Job[] = []): Tone {
  const isHouse = jobs.length > 1;
  if (!task) return isHouse ? toneOfHouse(jobs) : "plain";
  if (task.status === "calling") return "call";
  if (task.status === "confirmed") return isHouse ? toneOfHouse(jobs) : timeOfDay(task);
  const last = task.calls.at(-1);
  if (!last?.ended_at) return "plain";
  return last.verdict?.outcome === "declined" ? "no" : "maybe";
}
