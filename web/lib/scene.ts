/** Turns the state of a task, or of the whole request, into what the house should look like. */
import type { Task } from "./api";
import type { Lights, Pose, Scene } from "./stage";
import { isDone, type Job, whoFor } from "./useHouse";
import { passed } from "./words";

export type CallMoment = "ringing" | "talking" | "thinking";
export type Tone = "call" | "maybe" | "no" | "evening" | "day";

const whole = (pose: Pose) => ({ floor: pose, walls: pose, roof: pose });
const noLights: Lights = { cook: false, maid: false, driver: false };
const base = { sound: "ringing", lights: noLights, car: false, festive: false } as const;
const roleOf = (job: Job) => (job.plan.helper ?? whoFor(job))?.role;

/**
 * Between calls it is a house in the evening, and every real yes switches on that helper's light.
 * During a call its bricks move with the voices, and after it they show which part of the answer
 * stands. When everyone said yes, the festival lights go on.
 *
 * `booked` are the roles of everyone who comes, for the first screen.
 */
export function sceneFor(
  task: Task | null,
  moment: CallMoment,
  jobs: Job[] = [],
  booked: string[] = [],
): Scene {
  const tone = toneFor(task, jobs);
  const dark = tone === "evening" || tone === "call";
  if (jobs.length < 2) {
    return { ...(task ? sceneOfTask(task, moment) : sceneOfHouse(booked)), dark };
  }
  const done = jobs.filter(isDone).map(roleOf);
  const car = jobs.some((job) => roleOf(job) === "driver");
  if (!task || task.status === "confirmed") {
    return { ...sceneOfHouse(done), car, dark, festive: done.length === jobs.length };
  }
  // During a call the bricks belong to that call. Only the car stands apart.
  const lights = { ...noLights, driver: done.includes("driver") };
  return { ...sceneOfTask(task, moment), car, lights, dark };
}

type Drawn = Omit<Scene, "dark">;

function sceneOfHouse(yes: (string | undefined)[]): Drawn {
  const [cook, maid, driver] = ["cook", "maid", "driver"].map((role) => yes.includes(role));
  return { ...base, ...whole("set"), lights: { cook, maid, driver }, car: driver };
}

function sceneOfTask(task: Task, moment: CallMoment): Drawn {
  if (task.status === "awaiting_approval") return sceneOfHouse([]);
  if (task.status === "calling") return { ...base, ...whole("call"), sound: moment };
  if (task.status === "confirmed") {
    return { ...sceneOfHouse(["cook", "maid", task.helper.role]), festive: true };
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

export function toneFor(task: Task | null, jobs: Job[] = []): Tone {
  if (!task) return "evening";
  if (task.status === "calling") return "call";
  if (task.status === "confirmed") return jobs.length > 1 ? "evening" : timeOfDay(task);
  const last = task.calls.at(-1);
  if (!last?.ended_at) return "evening";
  return last.verdict?.outcome === "declined" ? "no" : "maybe";
}
