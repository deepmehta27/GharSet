import { useRef, useState } from "react";

import { type Helper, hearRequest } from "@/lib/api";
import { useTalk } from "@/lib/talk";
import type { Board } from "@/lib/useBoard";
import { useMic } from "@/lib/useMic";
import { usePhoto } from "@/lib/usePhoto";
import { clockNow, dayFromToday, type Language, LANGUAGES, OWN_NAMES, REQUESTS } from "@/lib/words";

import { AskFirst } from "./AskFirst";
import { Face } from "./Face";
import list from "./list.jpg";
import { BigMic, Mic, MicNote } from "./Mic";
import { PhotoButton, PhotoCheck } from "./Photo";

// The first two also work when Sarvam can't be reached, with answers saved from a real run.
const SAMPLES = [
  "Kal 4 log dinner pe hain. Sunita 6 baje aaye, Lakshmi 4 baje safai kare, Ramesh 7 baje station jaaye.",
  "Kal 4 log dinner pe hain, Sunita ko bol do 6 baje aaye",
  "कल सुबह 8 बजे ड्राइवर को बोलो एयरपोर्ट जाना है",
];

const MAX_TEXT = 400;

interface Props {
  helpers: Helper[];
  /** Who already said yes, and to what. */
  board: Board;
  busy: boolean;
  /** With a language, the helper is called in that one. */
  onAsk: (text: string, speaks?: Language) => void;
  /** Someone from the list, without saying anything. */
  onPick: (helper: Helper) => void;
  /** The language they spoke, or null if we can't tell or can't speak it. */
  onHeard: (language: string | null) => void;
}

/** What we do with a tap further down is shown at the top. */
const toTop = () => window.scrollTo({ top: 0, behavior: "smooth" });

/** Everyone of this home. The backup comes last, because you rarely start with them. */
function Helpers({ helpers, board, busy, onPick }: Omit<Props, "onAsk" | "onHeard">) {
  const t = useTalk();
  const everyone = [...helpers].sort((a, b) => a.backup_order - b.backup_order);
  return (
    <ul className="card people" aria-label={t.home.helpers}>
      {everyone.map((helper) => {
        const booking = board[helper.id];
        const first = everyone.find((other) => other.role === helper.role)!;
        const does = booking ? t.home.change : t.home.call;
        return (
          <li key={helper.id} data-state={booking ? "done" : undefined}>
            <Face helper={helper} sure={!!booking} />
            <div>
              <h2>{t.name(helper.name)}</h2>
              <small>
                {t.job(helper)}
                {first !== helper && <i>{t.home.backup(helper.name, first.name)}</i>}
              </small>
              {booking && (
                <p className="status">
                  {t.home.coming(t.when(booking))}
                </p>
              )}
            </div>
            <button
              type="button"
              className={booking ? "quiet" : "second"}
              aria-label={`${does} ${t.name(helper.name)}`}
              disabled={busy}
              onClick={() => onPick(helper)}
            >
              {does}
            </button>
          </li>
        );
      })}
    </ul>
  );
}

/** Who still comes today or tomorrow, so nobody has to look for it. */
function Soon({ helpers, board }: Pick<Props, "helpers" | "board">) {
  const t = useTalk();
  const days = [dayFromToday(0), dayFromToday(1)];
  const coming = helpers
    .flatMap((helper) => {
      const booking = board[helper.id];
      const over = booking?.day === days[0] && booking.time.slice(0, 5) < clockNow();
      return booking && days.includes(booking.day) && !over ? [{ helper, booking }] : [];
    })
    .sort((a, b) =>
      `${a.booking.day} ${a.booking.time}`.localeCompare(`${b.booking.day} ${b.booking.time}`),
    );
  if (!coming.length) return null;
  return (
    <section className="card soon" aria-labelledby="soon">
      <h2 id="soon">{t.home.soon}</h2>
      <ul>
        {coming.map(({ helper, booking }) => (
          <li key={helper.id}>
            <b>{t.name(helper.name)}</b>
            <span>{t.when(booking)}</span>
          </li>
        ))}
      </ul>
    </section>
  );
}

export function Ask({ helpers, board, busy, onAsk, onPick, onHeard }: Props) {
  const t = useTalk();
  // With a real helper, the made-up ones of the demo have no place here.
  const real = helpers.find((helper) => helper.real);
  const [text, setText] = useState("");
  const [typing, setTyping] = useState(false);
  /** What we are making a plan of. */
  const [asked, setAsked] = useState("");
  const box = useRef("");
  const last = useRef({ from: "", before: "", box: "" });
  const put = (now: string) => {
    box.current = now;
    setText(now);
  };
  // Speaking again replaces what they said before, and another photo replaces the last one.
  // Everything else in the box stays, so they can also say what is wrong with a list we read.
  const write = (from: "voice" | "photo", ours: string) => {
    const now = box.current;
    const again = from === last.current.from && now === last.current.box;
    const before = again ? last.current.before : now.trim();
    const line = from === "photo" || before.includes("\n") ? "\n" : " ";
    put((before ? before + line + ours : ours).slice(0, MAX_TEXT));
    last.current = { from, before, box: box.current };
  };
  const mic = useMic(hearRequest, ({ text: heard, language }) => {
    onHeard(language);
    // They cleared the list we read, so its photo can go too.
    if (!photo.reading && !box.current.trim()) photo.drop();
    write("voice", heard);
    // The next screen shows what we understood, and nobody is called from there without a tap.
    if (!open) ask(box.current);
  });
  const photo = usePhoto(({ text: read }) => write("photo", read));
  // Without a microphone, typing is the first thing to offer.
  const open =
    typing || !!text || photo.reading || !!photo.picture || !!photo.error || mic.possible === false;
  /** Don't listen to the room while they look for their list. What they already said still counts. */
  const stopListening = () => {
    if (mic.state !== "writing") mic.cancel();
  };
  const ask = (request: string, language?: Language) => {
    mic.cancel();
    photo.drop();
    setAsked(request);
    toTop();
    onAsk(request, language);
  };
  const clear = () => {
    mic.cancel();
    photo.drop();
    put("");
    setTyping(false);
  };

  return (
    <>
      <h1>{t.home.title}</h1>
      {!busy && <Soon helpers={helpers} board={board} />}
      {busy ? (
        <div className="talk">
          <p className="said">“{asked}”</p>
          <BigMic mic={mic} thinking />
        </div>
      ) : !open ? (
        <div className="talk">
          <p className="lead">{t.home.lead}</p>
          <BigMic mic={mic} thinking={false} />
          {mic.error ? <MicNote mic={mic} /> : <p className="example">{t.home.example(real?.name ?? "Sunita")}</p>}
          <div className="ways">
            <button
              type="button"
              className="quiet mic"
              onClick={() => {
                stopListening();
                setTyping(true);
              }}
            >
              <svg viewBox="0 0 24 24" aria-hidden="true">
                <path d="M5 19l1-4L16.5 4.5l3 3L9 18z" />
              </svg>
              {t.home.type}
            </button>
            <PhotoButton photo={photo} disabled={false} className="quiet mic" onOpen={stopListening} />
          </div>
        </div>
      ) : (
        <form
          className="card ask"
          onSubmit={(event) => {
            event.preventDefault();
            if (text.trim()) ask(text.trim());
          }}
        >
          <PhotoCheck photo={photo} />
          <label htmlFor="request">{t.box.label}</label>
          <textarea
            id="request"
            rows={2}
            maxLength={MAX_TEXT}
            autoFocus={typing}
            placeholder={t.box.placeholder}
            value={text}
            onChange={(event) => put(event.target.value)}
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
            <Mic mic={mic} disabled={false} />
            <PhotoButton photo={photo} disabled={false} onOpen={stopListening} />
            <button type="submit" className="main" disabled={!text.trim()}>
              {t.box.plan}
            </button>
          </div>
          {mic.error && <MicNote mic={mic} />}
          {mic.possible && (
            <button type="button" className="quiet" onClick={clear}>
              {t.box.back}
            </button>
          )}
        </form>
      )}
      {helpers.length > 0 && (
        <Helpers helpers={helpers} board={board} busy={busy} onPick={onPick} />
      )}
      {!real && (
        <section className="samples">
          <h2>{t.home.samples}</h2>
          {SAMPLES.map((sample) => (
            <button key={sample} type="button" disabled={busy} onClick={() => ask(sample)}>
              {sample}
            </button>
          ))}
          <button
            type="button"
            className="list"
            disabled={busy || photo.reading}
            onClick={() => {
              stopListening();
              toTop();
              void photo.read(async () => (await fetch(list.src)).blob());
            }}
          >
            <img src={list.src} alt="" />
            {t.home.list}
          </button>
          <p id="languages">{t.home.languages}</p>
          <div className="chips" role="group" aria-labelledby="languages">
            {LANGUAGES.map((name) => (
              <button
                key={name}
                type="button"
                title={name}
                disabled={busy}
                onClick={() => ask(REQUESTS[name], name)}
              >
                {OWN_NAMES[name]}
              </button>
            ))}
          </div>
        </section>
      )}
      {helpers.length > 0 && <AskFirst listening={busy || mic.state !== "off"} />}
      <p className="mic-note">{t.box.privacy}</p>
    </>
  );
}
