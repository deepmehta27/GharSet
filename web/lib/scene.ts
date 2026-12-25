/** Turns the state of a task into what the house should look like. */
import type { Task } from "./api";
import type { Pose, Scene } from "./stage";
import { passed } from "./words";

export type CallMoment = "ringing" | "talking" | "thinking";
export type Tone = "plain" | "call" | "maybe" | "no" | "evening" | "day";

const whole = (pose: Pose) => ({ floor: pose, walls: pose, roof: pose });
const base = { sound: "ringing", lit: false, dark: false } as const;

export function sceneFor(task: Task | null, moment: CallMoment): Scene {
  if (!task || task.status === "awaiting_approval") return { ...base, ...whole("loose") };
  if (task.status === "calling") return { ...base, ...whole("call"), sound: moment, dark: true };
  if (task.status === "confirmed") {
    return { ...base, ...whole("set"), lit: true, dark: toneFor(task) === "evening" };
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

export function toneFor(task: Task | null): Tone {
  if (!task) return "plain";
  if (task.status === "calling") return "call";
  if (task.status === "confirmed") {
    const hour = Number(task.arrive_at.split(":")[0]);
    return hour >= 17 || hour < 6 ? "evening" : "day";
  }
  const last = task.calls.at(-1);
  if (!last?.ended_at) return "plain";
  return last.verdict?.outcome === "declined" ? "no" : "maybe";
}
