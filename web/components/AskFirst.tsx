import { useEffect, useRef, useState } from "react";

import { sound } from "@/lib/sound";
import { useTalk } from "@/lib/talk";
import { OWN_NAMES } from "@/lib/words";

/** Made with backend/scripts/dub_ask.py: spoken in Hindi, and dubbed into the others. */
export const ASKED_IN = ["Hindi", "Marathi", "Kannada"] as const;
type Asked = (typeof ASKED_IN)[number];

const fileOf = (language: Asked) => `/ask/${language.toLowerCase()}.m4a`;
const nameOf = (language: Asked) => `gharset-${language.toLowerCase()}.m4a`;

/** On a phone this opens WhatsApp and the rest. False if the browser can't, then it is saved. */
async function share(language: Asked): Promise<boolean> {
  try {
    const recording = await (await fetch(fileOf(language))).blob();
    // Chrome refuses to share audio/mp4, which is what the server calls it.
    const file = new File([recording], nameOf(language), { type: "audio/x-m4a" });
    if (!navigator.canShare?.({ files: [file] })) return false;
    await navigator.share({ files: [file] });
    return true;
  } catch (problem) {
    // They closed the list of apps again.
    return (problem as Error).name === "AbortError";
  }
}

function save(language: Asked) {
  const link = document.createElement("a");
  link.href = fileOf(language);
  link.download = nameOf(language);
  link.click();
}

interface Props {
  /** The microphone is open, so nothing may play: we would hear it as their request. */
  listening: boolean;
}

/**
 * A voice message for a helper, before the first real call. It says that an AI would like to call
 * and that no is fine. We don't send it, the user does.
 */
export function AskFirst({ listening }: Props) {
  const t = useTalk();
  const [playing, setPlaying] = useState<Asked>();
  const player = useRef<HTMLAudioElement>(null);

  function stop() {
    player.current?.pause();
    player.current = null;
    setPlaying(undefined);
  }
  useEffect(() => () => player.current?.pause(), []);
  useEffect(() => {
    if (listening) stop();
  }, [listening]);

  function play(language: Asked) {
    const again = playing === language;
    stop();
    if (again) return;
    sound.unlock();
    const audio = (player.current = new Audio(fileOf(language)));
    const over = () => {
      if (player.current === audio) stop();
    };
    audio.onended = over;
    setPlaying(language);
    void audio.play().catch(over);
  }

  return (
    <section className="card ask-first" aria-labelledby="ask-first">
      <h2 id="ask-first">{t.askFirst.title}</h2>
      <p>{t.askFirst.why}</p>
      <ul>
        {ASKED_IN.map((language) => (
          <li key={language}>
            <button
              type="button"
              className="second"
              disabled={listening}
              aria-pressed={playing === language}
              aria-label={`${playing === language ? t.askFirst.stop : t.askFirst.play} ${OWN_NAMES[language]}`}
              onClick={() => play(language)}
            >
              <svg viewBox="0 0 24 24" aria-hidden="true">
                <path d={playing === language ? "M7 6h10v12H7z" : "M8 5l11 7-11 7z"} />
              </svg>
              {OWN_NAMES[language]}
            </button>
            <button
              type="button"
              className="quiet"
              aria-label={`${t.askFirst.send} ${OWN_NAMES[language]}`}
              onClick={async () => {
                if (!(await share(language))) save(language);
              }}
            >
              {t.askFirst.send}
            </button>
          </li>
        ))}
      </ul>
      <p className="means">{t.askFirst.means}</p>
      <small>{t.askFirst.made}</small>
    </section>
  );
}
