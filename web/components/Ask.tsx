import { useRef, useState } from "react";

import { type Helper, hearRequest } from "@/lib/api";
import { useMic } from "@/lib/useMic";
import { type Language, LANGUAGES, OWN_NAMES, REQUESTS } from "@/lib/words";

import { Mic, MicNote } from "./Mic";

// The first two also work when Sarvam can't be reached, with answers saved from a real run.
const SAMPLES = [
  "Kal 4 log dinner pe hain. Sunita 6 baje aaye, Lakshmi 4 baje safai kare, Ramesh 7 baje station jaaye.",
  "Kal 4 log dinner pe hain, Sunita ko bol do 6 baje aaye",
  "कल सुबह 8 बजे ड्राइवर को बोलो एयरपोर्ट जाना है",
];

const MAX_TEXT = 400;

/** Nothing in the box is their own, so it may be replaced. */
const isExample = (text: string) => !text.trim() || Object.values(REQUESTS).includes(text);

interface Props {
  helpers: Helper[];
  busy: boolean;
  /** With a language, the helper is called in that one. */
  onAsk: (text: string, speaks?: Language) => void;
  /** The language they spoke, or null if we can't tell or can't speak it. */
  onHeard: (language: string | null) => void;
}

export function Ask({ helpers, busy, onAsk, onHeard }: Props) {
  const [text, setText] = useState("");
  const [speaks, setSpeaks] = useState<Language>();
  const spoken = useRef("");
  // They see what we heard before anything happens with it. Speaking again replaces what they
  // said before, but never what they typed.
  const mic = useMic(hearRequest, ({ text: heard, language }) => {
    onHeard(language);
    const before = spoken.current;
    spoken.current = heard;
    setText((now) => {
      const typed = now.trim();
      return !isExample(now) && typed !== before ? `${typed} ${heard}`.slice(0, MAX_TEXT) : heard;
    });
  });
  const ask = (request: string, language?: Language) => {
    mic.cancel();
    onAsk(request, language);
  };
  /** Also shows a request in that language, but never in place of their own words. */
  const pick = (language: Language) => {
    const next = speaks === language ? undefined : language;
    if (isExample(text)) setText(next ? REQUESTS[next] : "");
    setSpeaks(next);
  };
  return (
    <>
      <h1>
        Say it once.
        <br />
        Get a real yes.
      </h1>
      <p className="lead">
        GharSet calls your cook, maid and driver in any of {LANGUAGES.length} Indian languages, works
        out if they really agreed, and asks you before every call.
      </p>
      <form
        className="card ask"
        onSubmit={(event) => {
          event.preventDefault();
          if (text.trim()) ask(text.trim(), speaks);
        }}
      >
        <p id="speaks" className="speaks">
          Your helper speaks
        </p>
        <div className="chips languages" role="group" aria-labelledby="speaks">
          {LANGUAGES.map((name) => (
            <button
              key={name}
              type="button"
              title={name}
              aria-pressed={speaks === name}
              disabled={busy}
              onClick={() => pick(name)}
            >
              {OWN_NAMES[name]}
            </button>
          ))}
        </div>
        <label htmlFor="request">Who should come, and when?</label>
        <textarea
          id="request"
          rows={2}
          maxLength={MAX_TEXT}
          placeholder="In your language, English or a mix"
          value={text}
          onChange={(event) => setText(event.target.value)}
          onKeyDown={(event) => {
            // While typing Hindi or Marathi, Enter picks the suggested word. Don't send then.
            const picking = event.nativeEvent.isComposing || event.keyCode === 229;
            if (event.key === "Enter" && !event.shiftKey && !picking) {
              event.preventDefault();
              event.currentTarget.form?.requestSubmit();
            }
          }}
        />
        <div className="speak">
          <Mic mic={mic} disabled={busy} />
          <button type="submit" className="main" disabled={busy || !text.trim()}>
            {busy ? "Reading it" : "Make a plan"}
          </button>
        </div>
        <MicNote mic={mic} />
      </form>
      <div className="samples">
        <p>Or try one of these</p>
        {SAMPLES.map((sample) => (
          <button
            key={sample}
            type="button"
            disabled={busy}
            onClick={() => ask(sample, speaks)}
          >
            {sample}
          </button>
        ))}
      </div>
      {helpers.length > 0 && (
        <ul className="helpers" aria-label="Helpers in this demo home">
          {helpers.map((helper) => (
            <li key={helper.id}>
              <b>{helper.name}</b> {helper.role},{" "}
              {helper.backup_order > 1 ? helper.language : (speaks ?? helper.language)}
              {helper.backup_order > 1 && ", backup"}
            </li>
          ))}
        </ul>
      )}
    </>
  );
}
