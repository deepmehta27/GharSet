/** Hindi for what comes from the backend in English: names, times and whole sentences. */
import { dayFromToday, keepTimes } from "./words";

const NAMES: Record<string, string> = {
  Sunita: "सुनीता",
  Rekha: "रेखा",
  Lakshmi: "लक्ष्मी",
  Ramesh: "रमेश",
};
const ROLES: Record<string, string> = { cook: "खाना", maid: "सफाई", driver: "ड्राइवर" };
const LANGUAGES: Record<string, string> = {
  Hindi: "हिन्दी",
  Marathi: "मराठी",
  Kannada: "कन्नड़",
  Tamil: "तमिल",
  Telugu: "तेलुगु",
  Bengali: "बंगाली",
  Gujarati: "गुजराती",
  Malayalam: "मलयालम",
  Punjabi: "पंजाबी",
  Odia: "ओड़िया",
};
const WEEKDAYS = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"];
const IN_HINDI = ["रविवार", "सोमवार", "मंगलवार", "बुधवार", "गुरुवार", "शुक्रवार", "शनिवार"];
/** The common ones. Anything else stays off the screen, because it is in English. */
const OCCASIONS: Record<string, string> = {
  dinner: "डिनर",
  lunch: "लंच",
  breakfast: "नाश्ता",
  party: "पार्टी",
  cleaning: "सफाई",
  cooking: "खाना",
};

export const name = (english: string) => NAMES[english] ?? english;
export const role = (english: string) => ROLES[english] ?? english;
export const language = (english: string) => LANGUAGES[english] ?? english;
export const occasion = (english: string) => OCCASIONS[english.trim().toLowerCase()];

export function day(date: string): string {
  const near = ["आज", "कल", "परसों"].find((_, days) => date === dayFromToday(days));
  return near ?? IN_HINDI[new Date(`${date}T12:00:00Z`).getUTCDay()];
}

/** The same four parts of the day as on the phone. */
export function time(clock: string): string {
  const [hour, minute] = clock.split(":").map(Number);
  const part =
    hour >= 4 && hour < 12
      ? "सुबह"
      : hour >= 12 && hour < 16
        ? "दोपहर"
        : hour >= 16 && hour < 20
          ? "शाम"
          : "रात";
  const minutes = minute ? `:${String(minute).padStart(2, "0")}` : "";
  return `${part} ${hour % 12 || 12}${minutes} बजे`;
}

/** What can stand in a gap, and how to say it in Hindi. */
const GAPS: Record<string, [string, (found: string) => string]> = {
  name: ["\\p{L}+", name],
  names: [".+", (list) => list.replace(/\p{L}+/gu, name).replace(/ and /g, " और ")],
  role: ["\\w+", role],
  language: ["\\w+", language],
  day: [WEEKDAYS.join("|"), (word) => IN_HINDI[WEEKDAYS.indexOf(word)]],
  time: [
    "\\d+(?::\\d\\d)? [AP]M",
    (words) => {
      const [, hour, minute = "00", half] = words.match(/(\d+)(?::(\d\d))? ([AP]M)/)!;
      return time(`${(Number(hour) % 12) + (half === "PM" ? 12 : 0)}:${minute}`);
    },
  ],
  count: ["\\d+", (number) => number],
  text: [".+", (words) => words],
  other: [".+", (words) => words.replace(/ or /g, " या ")],
};

/** Every sentence of the backend and of our own code that can end up on the screen. */
export const MESSAGES: Record<string, string> = {
  // The plan.
  "Who should I call?": "किसे फोन करूं?",
  "{text} is not in your helper list. Who should I call?":
    "{text} आपकी लिस्ट में नहीं है। किसे फोन करूं?",
  "Which day should they come?": "किस दिन आना है?",
  "What time should they come?": "कितने बजे आना है?",
  "Is {count} in the morning or the evening?": "{count} बजे सुबह या शाम?",
  "That time has already passed. When should they come?": "वह समय निकल चुका है। कब आना है?",
  "You didn't name anyone, so I picked {name}, your {role}.":
    "आपने नाम नहीं लिया, इसलिए मैंने {name} को चुना।",
  "I took the time as {time}.": "मैंने समय {time} माना है।",
  "I may have missed someone. Please check.": "शायद कोई छूट गया है। एक बार देख लीजिए।",
  "I can plan {count} helpers at a time. Ask me for the others after this.":
    "एक बार में {count} लोगों को बुला सकती हूं। बाकी के लिए बाद में बोलिए।",
  "You also said {name}, but I have no plan for them.":
    "आपने {name} का नाम भी लिया, पर उनके लिए कुछ समझ नहीं आया।",
  "I have {count} plans for {name}. If one of them is wrong, don't call for it.":
    "{name} का नाम {count} बार है। जो गलत हो, उसके लिए फोन मत कीजिए।",
  "You said {time} once, so I used it for {names}.":
    "आपने {time} एक ही बार कहा, इसलिए मैंने वही समय {names} के लिए लिया।",
  // The photo.
  "Only one of my two readers could read this. Please check every day and time.":
    "इसे दो में से एक ही मॉडल पढ़ पाया। हर दिन और समय देख लीजिए।",
  "My two readers saw very different things. Please check every word.":
    "दोनों मॉडल ने अलग-अलग पढ़ा। हर शब्द देख लीजिए।",
  "Your list is long, so I only took the first part.": "लिस्ट लंबी है, इसलिए मैंने शुरू का हिस्सा ही लिया।",
  "“{text}”: is that {other}?": "“{text}”: सही क्या है, {other}?",
  "“{text}”: does it say “{other}”?": "“{text}”: क्या इसमें “{other}” लिखा है?",
  "That photo is too big. Please try another one.": "यह फोटो बहुत बड़ी है। दूसरी फोटो दीजिए।",
  "I can't open that photo. Please try another one.": "यह फोटो नहीं खुल रही। दूसरी फोटो दीजिए।",
  "I can't open that photo. Please try another one, or type your list.":
    "यह फोटो नहीं खुल रही। दूसरी फोटो दीजिए, या लिख दीजिए।",
  "I can't find any writing in that photo. Please try again, or type it.":
    "इस फोटो में कुछ लिखा नहीं मिला। फिर से कोशिश कीजिए, या लिख दीजिए।",
  "Reading the photo took too long. Please try again, or type it.":
    "फोटो पढ़ने में बहुत देर लगी। फिर से कोशिश कीजिए, या लिख दीजिए।",
  "Sarvam could not read that photo. Please try again, or type it.":
    "यह फोटो पढ़ी नहीं गई। फिर से कोशिश कीजिए, या लिख दीजिए।",
  // The call and what comes after it.
  "Call {name}": "{name} को फोन करें",
  "Call {name} once more": "{name} को एक बार फिर फोन करें",
  "Try {name} again": "{name} को फिर से फोन करें",
  "Call {name} again to fix {day}, {time}": "{name} को फिर फोन करें, {day} {time} पक्का करने के लिए",
  "OK, {time}": "हां, {time} ठीक है",
  "OK, at {time}": "हां, {time} ठीक है",
  "OK, on {day}": "हां, {day} ठीक है",
  "OK, on {day} at {time}": "हां, {day} {time} ठीक है",
  "Stop here": "यहीं रुकें",
  "Not now": "अभी नहीं",
  "Stopped. No one is booked.": "रोक दिया। किसी का आना पक्का नहीं है।",
  "Stopped, but I can't hang up a real call. Please tell {name} yourself.":
    "रोक दिया, पर असली फोन मैं नहीं काट सकती। {name} को आप ही बता दीजिए।",
  "I don't know how the call to {name} went. Please ask them.":
    "पता नहीं चला कि {name} से क्या बात हुई। उनसे पूछ लीजिए।",
  "I don't know how the call to {name} went. Please ask them. There is no one else to call.":
    "पता नहीं चला कि {name} से क्या बात हुई। उनसे पूछ लीजिए। और किसी को फोन नहीं कर सकती।",
  "I couldn't check what {name} said. Please read it yourself.":
    "{name} की बात मैं जांच नहीं पाई। आप ही पढ़ लीजिए।",
  "I couldn't check what {name} said. Please read it yourself. There is no one else to call.":
    "{name} की बात मैं जांच नहीं पाई। आप ही पढ़ लीजिए। और किसी को फोन नहीं कर सकती।",
  "Real calls only work on the owner's computer.": "असली फोन सिर्फ मालिक के कंप्यूटर से लगता है।",
  "Stopped, but {name} said yes. Please tell them.": "रोक दिया, पर {name} ने हां कह दिया है। उन्हें बता दीजिए।",
  "Call {name} in {language}?": "{name} को {language} में फोन करूं?",
  "Calling {name} in {language}.": "{name} को {language} में फोन लग रहा है।",
  "Something changed since you looked. Please check again.": "इस बीच कुछ बदल गया। एक बार फिर देखिए।",
  "That is not possible right now.": "अभी यह नहीं हो सकता।",
  "That helper is not in your list.": "ये आपकी लिस्ट में नहीं हैं।",
  "I can plan up to {count} days ahead.": "मैं {count} दिन आगे तक ही बुला सकती हूं।",
  "I already called {name} {count} times.": "{name} को {count} बार फोन कर चुकी हूं।",
  "I already called {name} {count} times today. Please call them yourself.":
    "{name} को आज {count} बार फोन कर चुकी हूं। अब आप ही फोन कर लीजिए।",
  "I only call people between 8 AM and 10 PM.": "मैं सुबह 8 से रात 10 बजे के बीच ही फोन करती हूं।",
  "{name} has not agreed to these calls.": "{name} ने ऐसे फोन के लिए हां नहीं कहा है।",
  "That time has already passed.": "वह समय निकल चुका है।",
  "This call is already over.": "यह फोन कट चुका है।",
  "I can't play that recording. Please type it instead.": "यह आवाज़ नहीं चल रही। लिख दीजिए।",
  "That was too long. Please keep it short.": "यह बहुत लंबा था। थोड़ा छोटा बोलिए।",
  "I didn't hear anything. Please try again, or type it.":
    "कुछ सुनाई नहीं दिया। फिर से बोलिए, या लिख दीजिए।",
  "Please tap a button for this.": "इसके लिए बटन दबाइए।",
  // Limits.
  "That was a lot at once. Please wait a minute and try again.":
    "एक साथ बहुत हो गया। एक मिनट रुककर फिर कोशिश कीजिए।",
  "You have used all your live tries for today. The sample request and the scripted answers still work.":
    "आज की आपकी सारी कोशिशें हो गईं। नमूने और तैयार जवाब अब भी चलते हैं।",
  "GharSet has used all its live tries for today. The sample request and the scripted answers still work.":
    "आज GharSet की सारी कोशिशें हो गईं। नमूने और तैयार जवाब अब भी चलते हैं।",
  "Voice is used up for today. You can still type.": "आज के लिए आवाज़ बंद है। आप लिख सकते हैं।",
  "Photos are used up for today. You can still type or speak.":
    "आज के लिए फोटो बंद है। आप बोल या लिख सकते हैं।",
  "Sarvam is not answering right now. Please try again.":
    "अभी Sarvam से जवाब नहीं आ रहा। फिर से कोशिश कीजिए।",
  "Sarvam sent an answer we could not read. Please try again.":
    "Sarvam का जवाब समझ नहीं आया। फिर से कोशिश कीजिए।",
  "Too many requests right now. Please wait a moment.": "अभी बहुत लोग हैं। थोड़ा रुकिए।",
  // Our own code in the browser.
  "GharSet is taking too long. Please try again.": "बहुत देर लग रही है। फिर से कोशिश कीजिए।",
  "I can't reach GharSet. Check your internet and try again.":
    "इंटरनेट नहीं मिल रहा। देखकर फिर से कोशिश कीजिए।",
  "Something in there doesn't look right.": "इसमें कुछ ठीक नहीं लग रहा।",
  "GharSet isn't answering right now. Please try again.": "अभी जवाब नहीं आ रहा। फिर से कोशिश कीजिए।",
  "That took too long. Please try again.": "बहुत देर लग गई। फिर से कोशिश कीजिए।",
  "I couldn't stop the call to {name}. Please check your internet.":
    "{name} का फोन नहीं रोक पाई। अपना इंटरनेट देखिए।",
  "{name} had already said yes. Please tell them if you don't need them.":
    "{name} ने हां कह दिया था। अगर उन्हें नहीं बुलाना, तो बता दीजिए।",
  "I can't use your microphone. Allow it in your browser, or type it instead.":
    "माइक नहीं चल रहा। ब्राउज़र में उसकी इजाज़त दीजिए, या लिख दीजिए।",
  "Your browser can't record right now. Please type it instead.": "अभी आवाज़ नहीं ली जा सकती। लिख दीजिए।",
  "I didn't hear anything. Tap Speak to try again, or type it.":
    "कुछ सुनाई नहीं दिया। फिर से बोलने के लिए दबाइए, या लिख दीजिए।",
};

const GAP = /\{(\w+)\}/;
const literal = (text: string) => text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
const RULES = Object.entries(MESSAGES).map(([english, hindi]) => ({
  // Splitting on a group keeps the names of the gaps, so every second part is one.
  rule: new RegExp(
    `^${english
      .split(GAP)
      .map((part, index) => (index % 2 ? `(?<${part}>${GAPS[part][0]})` : literal(part)))
      .join("")}$`,
    "u",
  ),
  hindi,
}));

/** A sentence we don't know stays in English. That is better than hiding it. */
export function inHindi(english: string): string {
  const text = english.replaceAll("\u00a0", " ");
  for (const { rule, hindi } of RULES) {
    const found = rule.exec(text);
    if (!found) continue;
    const said = hindi.replace(/\{(\w+)\}/g, (_, gap: string) => GAPS[gap][1](found.groups![gap]));
    return keepTimes(said);
  }
  return english;
}
