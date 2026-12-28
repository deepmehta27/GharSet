/** Every word on the screen, in English and in Hindi. */
import { createContext, useContext } from "react";

import type { Call, Helper, Task } from "./api";
import * as hindi from "./hindi";
import type { Booking } from "./useBoard";
import * as words from "./words";

export type Screen = "English" | "Hindi";

/**
 * What a reply means, in the language of the screen. English if we have no Hindi, and nothing if it
 * would only repeat what they said.
 */
export function meaningOf(call: Call, screen: string) {
  const hi = screen === "hi" && !!call.reply_hi;
  const text = hi ? call.reply_hi : call.reply_en;
  if (!text || text === call.reply) return null;
  return { text, lang: hi ? "hi" : "en", translated: hi ? !!call.translated_hi : call.translated };
}

const list = (names: string[], and: string) =>
  names.length > 1 ? `${names.slice(0, -1).join(", ")} ${and} ${names.at(-1)}` : (names[0] ?? "");

/** "Tomorrow, 6 PM" in the middle of a sentence. */
const inside = (when: string) => when.replace(/^To/, "to");

const ENGLISH = {
  lang: "en",
  /** The other language, in its own words. */
  other: { screen: "Hindi" as Screen, label: "हिन्दी", show: "हिन्दी में दिखाएं" },

  name: (name: string) => name,
  names: (names: string[]) => list(names, "and"),
  job: (helper: Helper) => `${words.capital(helper.role)}, speaks ${helper.language}`,
  language: (name: string) => name,
  day: words.sayDay,
  time: words.sayTime,
  when: ({ day, time }: Partial<Booking>) =>
    words.keepTimes([day && words.sayDay(day), time && words.sayTime(time)].filter(Boolean).join(", ")),
  /** What it is for. Nothing if we only know who comes. */
  what: (occasion: string | null, people: number | null) =>
    [occasion ? words.capital(occasion) : "", people ? `for ${people}` : ""].filter(Boolean).join(" "),
  /** A sentence from the backend, or an error of our own. */
  say: words.keepTimes,
  /** What happened, in one line. */
  headline: (task: Task) => words.keepTimes(task.headline),

  demo: "Demo. No phone rings.",
  real: "Real phone calls",
  sound: { on: "Sound on", off: "Sound off" },
  ok: "OK",
  startOver: "Start over",
  saved: "Saved answer, Sarvam was not reachable",

  home: {
    title: "Who should come tomorrow?",
    lead: "Tell me, not your cook. I call them in their own language, and tell you who really said yes.",
    example: (name: string) => `“${name} should come at 6 tomorrow”`,
    type: "Type",
    you: "You said",
    helpers: "Your helpers",
    soon: "Coming soon",
    call: "Call",
    change: "Change",
    backup: (helper: string, first: string) => `If ${first} can't come`,
    confirmed: "Confirmed",
    coming: (when: string) => `Confirmed, ${inside(when)}`,
    samples: "Or try one of these",
    languages: "In 10 languages",
    list: "A photo of a handwritten list",
  },
  askFirst: {
    title: "Before the first real call, ask them",
    why: "Send your helper this voice message. It is not the call. They give their answer to you.",
    play: "Play",
    stop: "Stop",
    send: "Send",
    means:
      "“Hello. I'm an AI assistant, not a person. May I phone you to ask when you'll come to work? The call is recorded and written down. It's fine to say no. Give your answer to the person who sent you this.”",
    made: "Dubbed with Sarvam. Not checked by native speakers yet.",
  },
  box: {
    label: "Who should come, and when?",
    placeholder: "In your language, English or a mix",
    plan: "Make a plan",
    back: "Clear it",
    privacy:
      "Your voice and photos go to Sarvam. We don't keep them. Sarvam keeps a photo for up to 8 days.",
  },
  mic: {
    start: "Tap and speak",
    off: "Speak",
    asking: "Allow the microphone",
    listening: "Listening. Just talk",
    writing: "Writing it down",
    thinking: "Making a plan",
    privacy: "Your voice goes to Sarvam to be written down. We don't keep it.",
  },
  photo: {
    take: "Photo",
    input: "A photo of your list",
    yours: "The list you gave me",
    button: "Reading",
    reading: "Reading your list twice, to be sure",
    check: "Is this what it says? If not, change it in the box.",
  },
  plan: {
    who: "Who should I call?",
    day: (name?: string) => `Which day should ${name ?? "they"} come?`,
    time: (name?: string) => `What time should ${name ?? "they"} come?`,
    ready: (name: string) => `Shall I call ${name}?`,
    promise: "I only call with your OK.",
    call: (name: string) => `Yes, call ${name}`,
    calling: (name: string) => `Calling ${name}`,
    change: "Change",
    labels: {
      who: "Who",
      day: "Day",
      time: "Time",
      other: "Another time",
      speaks: "Speaks",
      occasion: "What for",
      people: "People",
      optional: "Optional",
    },
    back: "Back to everyone",
    rings: (name: string) => `This is a real call. ${name}'s phone will ring.`,
  },
  house: {
    title: "Is this right?",
    lead: (calls: number) => `${calls} calls, one at a time. I only call with your OK.`,
    count: (done: number, all: number) => `${done} of ${all} confirmed`,
    ready: (all: number) => `House ready. ${all}\u00a0of\u00a0${all} confirmed.`,
    open: (names: string[]) =>
      `${words.capital(list(names, "and"))} ${names.length > 1 ? "are" : "is"} still open.`,
    someone: "someone",
    who: "Who?",
    call: (name: string) => `Call ${name}`,
    calling: "Calling",
    see: "See the call",
    again: "Plan again",
    decide: "Decide",
    change: "Change",
    fill: "Fill it in",
    next: "Plan something else",
  },
  call: {
    simulated: "Simulated call",
    real: "Real phone call",
    waiting: "Waiting for the answer. It can take half a minute after the call ends",
    stopWaiting: "Stop waiting",
    calling: (name: string) => `Calling ${name}`,
    language: (name: string) => `In ${name}`,
    stop: "Stop the call",
    stopHere: "Stop here",
    says: (name: string) => `${name} says`,
    said: (name: string) => `${name} said`,
    answering: (name: string) => `${name} is answering`,
    checking: "Checking if that's a real yes",
    moment: "One moment",
    with: (kind: string, name: string) => `${kind} with ${name}`,
    /** What the question in the helper's language means. */
    meaning: (english: string, _planned: string) => english,
    you: (name: string) => `You are ${name}. What do you say?`,
    placeholder: "Any language. Try to fool it.",
    send: "Send",
    silent: "Don't pick up",
    scripted: "Play the scripted answer",
  },
  result: {
    asked: (when: string) => `You asked for ${inside(when)}.`,
    no: "No, leave it",
    calling: (label: string) => label.replace(/^Call /, "Calling "),
    speak: "You can also just say yes. Your voice goes to Sarvam to be written down. We don't keep it.",
    heard: (text: string, calls = false) =>
      `I heard “${text}”, so I didn't ${calls ? "call anyone" : "book anything"}. Tap what you want, or say yes.`,
    tellMe: "Hear this in",
    savedCall: "saved answer",
    translated: "Translated by Sarvam Mayura",
    translating: "Translating",
    both: "A yes you both agreed on",
    titles: {
      confirmed: "A real yes",
      declined: "That's a no",
      unclear: "Not a yes yet",
      counter_offer: "Yes, but not then",
      busy: "The line was busy",
      failed: "The call didn't go through",
      unknown: "I don't know how it went",
      silent: "No one picked up",
      stopped: "Call stopped",
      stillOn: "The call may still be going on",
    },
    why: "How I checked",
    checks: {
      "Same day and time": "Right day and time",
      "Clear yes": "A clear yes",
      "No contradiction": "No contradiction",
    } as Record<string, string>,
    detail: (detail: string, agreed: boolean) => (agreed ? `${detail}, and you agreed` : detail),
    passed: { yes: "Yes", no: "No", unknown: "Not checked" },
    earlier: "Earlier calls",
  },
};

export type Talk = typeof ENGLISH;

const HINDI: Talk = {
  lang: "hi",
  other: { screen: "English", label: "English", show: "Show in English" },

  name: hindi.name,
  names: (names) => list(names.map(hindi.name), "और"),
  job: (helper) => `${hindi.role(helper.role)}, ${hindi.language(helper.language)}`,
  language: hindi.language,
  day: hindi.day,
  time: hindi.time,
  when: ({ day, time }) =>
    words.keepTimes([day && hindi.day(day), time && hindi.time(time)].filter(Boolean).join(" ")),
  what: (occasion, people) =>
    [occasion && hindi.occasion(occasion), people && `${people} लोग`].filter(Boolean).join(", "),
  say: hindi.inHindi,
  headline: (task) => words.keepTimes(task.says.Hindi ?? hindi.inHindi(task.headline)),

  demo: "डेमो। फोन नहीं बजता।",
  real: "असली फोन",
  sound: { on: "आवाज़ चालू", off: "आवाज़ बंद" },
  ok: "ठीक है",
  startOver: "फिर से शुरू करें",
  saved: "सेव किया हुआ जवाब, Sarvam से बात नहीं हो पाई",

  home: {
    title: "कल किसे बुलाना है?",
    lead: "मुझे बताइए, कुक को नहीं। मैं सबको उनकी भाषा में फोन करूंगी, और बताऊंगी किसने पक्की हां कही।",
    example: (name) => `“${hindi.name(name)} कल शाम 6 बजे आए”`,
    type: "लिखें",
    you: "आपने कहा",
    helpers: "आपके घर के लोग",
    soon: "आने वाले हैं",
    call: "बुलाएं",
    change: "बदलें",
    backup: (_, first) => `${hindi.name(first)} न आ पाएं तो`,
    confirmed: "पक्का",
    coming: (when) => `पक्का, ${when}`,
    samples: "या इनमें से एक आज़माइए",
    languages: "10 भाषाओं में",
    list: "हाथ से लिखी लिस्ट की फोटो",
  },
  askFirst: {
    title: "असली फोन से पहले, उनसे पूछ लीजिए",
    why: "यह आवाज़ उन्हें भेज दीजिए। यह फोन नहीं है। जवाब वे आपको ही देंगे।",
    play: "सुनें",
    stop: "रोकें",
    send: "भेजें",
    means:
      "“नमस्ते। मैं एक AI असिस्टेंट हूं, इंसान नहीं। क्या मैं आपको फोन करके पूछ सकती हूं कि आप काम पर कब आएंगे? फोन की बातचीत रिकॉर्ड होगी और लिखी जाएगी। मना करना भी ठीक है। अपना जवाब उन्हें दीजिए, जिन्होंने यह भेजा है।”",
    made: "Sarvam से डब किया गया। इन भाषाओं के जानकारों ने अभी नहीं जांचा।",
  },
  box: {
    label: "किसे बुलाना है, और कब?",
    placeholder: "हिन्दी, अंग्रेज़ी या अपनी भाषा में",
    plan: "आगे बढ़ें",
    back: "मिटा दें",
    privacy:
      "आपकी आवाज़ और फोटो Sarvam को जाती है। हम उन्हें नहीं रखते। Sarvam फोटो 8 दिन तक रखता है।",
  },
  mic: {
    start: "दबाइए और बोलिए",
    off: "बोलें",
    asking: "माइक की इजाज़त दीजिए",
    listening: "सुन रही हूं, बोलिए",
    writing: "लिख रही हूं",
    thinking: "समझ रही हूं",
    privacy: "आपकी आवाज़ लिखने के लिए Sarvam को जाती है। हम उसे नहीं रखते।",
  },
  photo: {
    take: "फोटो",
    input: "आपकी लिस्ट की फोटो",
    yours: "आपकी दी हुई लिस्ट",
    button: "पढ़ रही हूं",
    reading: "दो बार पढ़ रही हूं, ताकि गलती न हो",
    check: "क्या लिस्ट में यही लिखा है? नहीं तो नीचे ठीक कर दीजिए।",
  },
  plan: {
    who: "किसे फोन करूं?",
    day: (name) => (name ? `${hindi.name(name)} को किस दिन बुलाना है?` : "किस दिन बुलाना है?"),
    time: (name) => (name ? `${hindi.name(name)} को कितने बजे बुलाना है?` : "कितने बजे बुलाना है?"),
    ready: (name) => `${hindi.name(name)} को फोन करूं?`,
    promise: "आपकी हां के बाद ही फोन करूंगी।",
    call: (name) => `हां, ${hindi.name(name)} को फोन करें`,
    calling: (name) => `${hindi.name(name)} को फोन लग रहा है`,
    change: "बदलें",
    labels: {
      who: "कौन",
      day: "दिन",
      time: "समय",
      other: "कोई और समय",
      speaks: "किस भाषा में",
      occasion: "किसलिए",
      people: "कितने लोग",
      optional: "ज़रूरी नहीं",
    },
    back: "सब पर वापस",
    rings: (name) => `यह असली फोन है। ${hindi.name(name)} का फोन सच में बजेगा।`,
  },
  house: {
    title: "क्या यह ठीक है?",
    lead: (calls) => `${calls} फोन, एक-एक करके। आपकी हां के बाद ही।`,
    count: (done, all) => `${all} में से ${done} पक्के`,
    ready: (all) => `घर तैयार है। ${all}\u00a0में\u00a0से\u00a0${all} पक्के।`,
    open: (names) => `${list(names.map(hindi.name), "और")} बाकी हैं।`,
    someone: "कोई एक",
    who: "कौन?",
    call: (name) => `${hindi.name(name)} को बुलाएं`,
    calling: "लग रहा है",
    see: "फोन देखें",
    again: "फिर से",
    decide: "फैसला करें",
    change: "बदलें",
    fill: "बताएं",
    next: "किसी और को बुलाएं",
  },
  call: {
    simulated: "नकली फोन",
    real: "असली फोन",
    waiting: "जवाब का इंतज़ार है। फोन कटने के बाद आधा मिनट लग सकता है",
    stopWaiting: "इंतज़ार न करें",
    calling: (name) => `${hindi.name(name)} को फोन लग रहा है`,
    language: (name) => `${hindi.language(name)} में`,
    stop: "फोन काटें",
    stopHere: "यहीं रुकें",
    says: (name) => `${hindi.name(name)} का जवाब`,
    said: (name) => `${hindi.name(name)} का जवाब`,
    answering: (name) => `${hindi.name(name)} जवाब दे रही हैं`,
    checking: "देख रही हूं, यह पक्की हां है या नहीं",
    moment: "एक मिनट",
    with: (kind, name) => `${hindi.name(name)} से ${kind}`,
    meaning: (_, planned) => {
      const [day, time] = planned.split("T");
      return words.keepTimes(`मैंने पूछा: क्या ${hindi.day(day)} ${hindi.time(time)} आना हो पाएगा?`);
    },
    you: (name) => `अब आप ${hindi.name(name)} हैं। क्या जवाब देंगे?`,
    placeholder: "किसी भी भाषा में",
    send: "भेजें",
    silent: "फोन न उठाएं",
    scripted: "तैयार जवाब सुनें",
  },
  result: {
    asked: (when) => `आपने ${when} कहा था।`,
    no: "नहीं, रहने दें",
    calling: (label) => label.replace("फोन करें", "फोन लग रहा है"),
    speak: "बोलकर भी हां कह सकते हैं। आपकी आवाज़ लिखने के लिए Sarvam को जाती है। हम उसे नहीं रखते।",
    heard: (text, calls) =>
      `मैंने “${text}” सुना, इसलिए ${calls ? "किसी को फोन" : "कुछ पक्का"} नहीं किया। जो चाहिए वह दबाइए, या हां बोलिए।`,
    tellMe: "इसे इस भाषा में सुनें",
    savedCall: "सेव किया हुआ जवाब",
    translated: "अनुवाद: Sarvam Mayura",
    translating: "अनुवाद हो रहा है",
    both: "आप दोनों की हां",
    titles: {
      confirmed: "पक्की हां",
      declined: "मना कर दिया",
      unclear: "अभी पक्की हां नहीं",
      counter_offer: "हां, पर दूसरे समय",
      busy: "फोन व्यस्त था",
      failed: "फोन नहीं लगा",
      unknown: "पता नहीं चला क्या हुआ",
      silent: "फोन नहीं उठाया",
      stopped: "फोन काट दिया",
      stillOn: "फोन शायद अब भी चल रहा है",
    },
    why: "मैंने कैसे जांचा",
    checks: {
      "Same day and time": "सही दिन और समय",
      "Clear yes": "साफ हां",
      "No contradiction": "बात नहीं बदली",
    },
    // These come from the models and the code, and only in English.
    detail: () => "",
    passed: { yes: "हां", no: "नहीं", unknown: "नहीं जांचा" },
    earlier: "पहले के फोन",
  },
};

export const TALK: Record<Screen, Talk> = { English: ENGLISH, Hindi: HINDI };

const TalkContext = createContext<Talk>(ENGLISH);
export const TalkProvider = TalkContext.Provider;
export const useTalk = () => useContext(TalkContext);

/** What came of a call, in a few words. */
export function callTitle(call: Task["calls"][number], t: Talk): string {
  const { titles } = t.result;
  if (call.verdict) return titles[call.verdict.outcome];
  // We can't hang up a real phone.
  if (!call.result) return call.simulated ? titles.stopped : titles.stillOn;
  return call.result in titles ? titles[call.result as keyof typeof titles] : titles.silent;
}
