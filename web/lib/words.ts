/** Dates, times and the words on screen. All dates are Indian dates. */
import type { Call, Helper, Task, Verdict } from "./api";

const noon = (day: string) => new Date(`${day}T12:00:00Z`);
const format = (day: string, options: Intl.DateTimeFormatOptions) =>
  new Intl.DateTimeFormat("en-IN", { ...options, timeZone: "UTC" }).format(noon(day));

export function dayFromToday(days: number): string {
  const date = new Date(Date.now() + days * 24 * 60 * 60 * 1000);
  return new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Kolkata" }).format(date);
}

export function sayDay(day: string): string {
  if (day === dayFromToday(0)) return "Today";
  if (day === dayFromToday(1)) return "Tomorrow";
  return format(day, { weekday: "long" });
}

export const weekday = (day: string) => format(day, { weekday: "short" });
export const dayNumber = (day: string) => String(noon(day).getUTCDate());

export function sayTime(time: string): string {
  const [hour, minute] = time.split(":").map(Number);
  const clock = minute ? `${hour % 12 || 12}:${String(minute).padStart(2, "0")}` : hour % 12 || 12;
  return `${clock} ${hour < 12 ? "AM" : "PM"}`;
}

/** "6 PM" never breaks over two lines. */
export const keepTimes = (text: string) => text.replace(/(\d) (AM|PM)/g, "$1\u00a0$2");

export const capital = (text: string) => text.charAt(0).toUpperCase() + text.slice(1);

export function title(occasion: string | null, people: number | null, helper: Helper): string {
  if (!occasion) return `${helper.name} at home`;
  return people ? `${capital(occasion)} for ${people}` : capital(occasion);
}

/** The three checks, in the order of the house: roof, walls, floor. */
export const CHECKS = [
  { name: "Same day and time", label: "Right day and time" },
  { name: "Clear yes", label: "A clear yes" },
  { name: "No contradiction", label: "No contradiction" },
] as const;

/** null means it never got that far, so there was nothing to check. */
export function passed(verdict: Verdict, name: string): boolean | null {
  return verdict.checks.find((check) => check.name === name)?.passed ?? null;
}

export const kindOfCall = (call: Call) => (call.simulated ? "Simulated call" : "Phone call");

/** The helper offered another time and the user said yes to it. */
export const accepted = (task: Task) =>
  task.status === "confirmed" && task.calls.at(-1)?.verdict?.outcome === "counter_offer";

export function callTitle(call: Call): string {
  if (call.verdict) {
    return {
      confirmed: "A real yes",
      declined: "That's a no",
      unclear: "Not a yes yet",
      counter_offer: "Yes, but not then",
    }[call.verdict.outcome];
  }
  if (call.result === "busy") return "The line was busy";
  if (call.result === "failed") return "The call didn't go through";
  return call.result ? "No one picked up" : "Call stopped";
}

/** The languages we can call in, with "yes, I'll see" in each. It sounds nice, and it is not a yes. */
const MAYBE = {
  Hindi: "Haan, dekhti hoon",
  Marathi: "Ho, baghte",
  Kannada: "ಹೂಂ, ನೋಡ್ತೀನಿ",
  Tamil: "சரி, பார்க்கலாம்",
  Telugu: "సరే, చూస్తాను",
  Bengali: "হ্যাঁ, দেখছি",
  Gujarati: "હા, જોઈશ",
  Malayalam: "ആ, നോക്കാം",
  Punjabi: "ਹਾਂ, ਦੇਖਦੀ ਹਾਂ",
  Odia: "ହଁ, ଦେଖିବି",
};
type Language = keyof typeof MAYBE;
export const LANGUAGES = Object.keys(MAYBE) as Language[];

/** Replies a judge can try with one tap. The times follow the plan. */
export function sampleReplies(arriveAt: string, language: string): string[] {
  const [hour, minute] = arriveAt.split(":").map(Number);
  const say = (h: number) =>
    `${h % 12 || 12}${minute ? `:${String(minute).padStart(2, "0")}` : ""}`;
  const maybe = MAYBE[language as Language] ?? MAYBE.Hindi;
  return [maybe, "Haan haan", `${say(hour)} nahi, ${say(hour + 1)} baje aaungi`];
}
