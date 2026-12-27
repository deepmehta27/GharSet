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

/** "Sunita", "Sunita and Ramesh", "Sunita, Lakshmi and Ramesh" */
export const listNames = (names: string[]) =>
  names.length > 1 ? `${names.slice(0, -1).join(", ")} and ${names.at(-1)}` : (names[0] ?? "");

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

/** The helper offered another time, or left the time out, and the user said yes to it. */
export const accepted = (task: Task) =>
  task.status === "confirmed" && task.calls.at(-1)?.verdict?.outcome !== "confirmed";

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

/**
 * Three answers to try in every language we can call in. "Yes, I'll see" and "yes, yes" sound nice
 * and are not a yes. The third one offers the next hour.
 */
const ANSWERS = {
  Hindi: ["Haan, dekhti hoon", "Haan haan", "{asked} nahi, {later} baje aaungi"],
  Marathi: ["Ho, baghte", "Ho ho", "{asked} nahi, {later} vajta yete"],
  Kannada: ["ಹೂಂ, ನೋಡ್ತೀನಿ", "ಹೂಂ ಹೂಂ", "{asked} ಗಂಟೆಗೆ ಆಗಲ್ಲ, {later} ಗಂಟೆಗೆ ಬರ್ತೀನಿ"],
  Tamil: ["சரி, பார்க்கலாம்", "சரி சரி", "{asked} மணிக்கு முடியாது, {later} மணிக்கு வரேன்"],
  Telugu: ["సరే, చూద్దాం", "సరే సరే", "{asked} గంటలకు కుదరదు, {later} గంటలకు వస్తాను"],
  Bengali: ["আচ্ছা, দেখি", "হ্যাঁ হ্যাঁ", "{asked}টায় হবে না, {later}টায় আসব"],
  Gujarati: ["હા, જોઈશ", "હા હા", "{asked} વાગ્યે નહીં ફાવે, {later} વાગ્યે આવીશ"],
  Malayalam: ["ആ, നോക്കാം", "ശരി ശരി", "{asked} മണിക്ക് പറ്റില്ല, {later} മണിക്ക് വരാം"],
  Punjabi: ["ਹਾਂ, ਦੇਖਦੇ ਹਾਂ", "ਹਾਂ ਹਾਂ", "{asked} ਵਜੇ ਨਹੀਂ, {later} ਵਜੇ ਆਵਾਂਗੀ"],
  Odia: ["ହଁ, ଦେଖିବି", "ହଁ ହଁ", "{asked}ଟାରେ ହେବ ନାହିଁ, {later}ଟାରେ ଆସିବି"],
};
/** Every language by its own name, because that is the one its speakers can find. */
export const OWN_NAMES = {
  Hindi: "हिन्दी",
  Marathi: "मराठी",
  Kannada: "ಕನ್ನಡ",
  Tamil: "தமிழ்",
  Telugu: "తెలుగు",
  Bengali: "বাংলা",
  Gujarati: "ગુજરાતી",
  Malayalam: "മലയാളം",
  Punjabi: "ਪੰਜਾਬੀ",
  Odia: "ଓଡ଼ିଆ",
  English: "English",
};

export type Language = keyof typeof ANSWERS;
export const LANGUAGES = Object.keys(ANSWERS) as Language[];

/** "Tomorrow 4 people are coming to eat. Ask the cook to come at 6 in the evening." */
export const REQUESTS: Record<Language, string> = {
  Hindi: "कल 4 लोग डिनर पर आ रहे हैं, कुक को बोलो शाम 6 बजे आए",
  Marathi: "उद्या 4 जण जेवायला येणार आहेत, कुकला संध्याकाळी 6 वाजता यायला सांगा",
  Kannada: "ನಾಳೆ 4 ಜನ ಊಟಕ್ಕೆ ಬರ್ತಿದ್ದಾರೆ, ಅಡುಗೆಯವರಿಗೆ ಸಂಜೆ 6 ಗಂಟೆಗೆ ಬರೋಕೆ ಹೇಳಿ",
  Tamil: "நாளைக்கு 4 பேர் சாப்பிட வர்றாங்க, சமையல்காரரை சாயங்காலம் 6 மணிக்கு வரச் சொல்லுங்க",
  Telugu: "రేపు 4 మంది భోజనానికి వస్తున్నారు, వంటమనిషిని సాయంత్రం 6 గంటలకు రమ్మని చెప్పండి",
  Bengali: "কাল 4 জন খেতে আসছে, রান্নার লোককে সন্ধ্যা 6টায় আসতে বলো",
  Gujarati: "કાલે 4 જણ જમવા આવે છે, રસોઈયાને સાંજે 6 વાગ્યે આવવાનું કહો",
  Malayalam: "നാളെ 4 പേർ ഭക്ഷണം കഴിക്കാൻ വരുന്നുണ്ട്, പാചകക്കാരിയോട് വൈകിട്ട് 6 മണിക്ക് വരാൻ പറയൂ",
  Punjabi: "ਕੱਲ੍ਹ 4 ਜਣੇ ਖਾਣੇ 'ਤੇ ਆ ਰਹੇ ਹਨ, ਕੁੱਕ ਨੂੰ ਸ਼ਾਮ 6 ਵਜੇ ਆਉਣ ਲਈ ਕਹੋ",
  Odia: "କାଲି 4 ଜଣ ଖାଇବାକୁ ଆସୁଛନ୍ତି, ରୋଷେୟାକୁ ସନ୍ଧ୍ୟା 6ଟାରେ ଆସିବାକୁ କୁହ",
};

/** Replies a judge can try with one tap. The times follow the plan. */
export function sampleReplies(arriveAt: string, language: string): string[] {
  const [hour, minute] = arriveAt.split(":").map(Number);
  const say = (h: number) =>
    `${h % 12 || 12}${minute ? `:${String(minute).padStart(2, "0")}` : ""}`;
  return (ANSWERS[language as Language] ?? ANSWERS.Hindi).map((answer) =>
    answer.replace("{asked}", say(hour)).replace("{later}", say(hour + 1)),
  );
}
