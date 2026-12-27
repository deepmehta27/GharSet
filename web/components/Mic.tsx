import { useTalk } from "@/lib/talk";
import type { useMic } from "@/lib/useMic";

type Microphone = ReturnType<typeof useMic>;

interface Props {
  mic: Microphone;
  disabled: boolean;
}

const Icon = () => (
  <svg viewBox="0 0 24 24" aria-hidden="true">
    <rect x="9" y="3" width="6" height="11" rx="3" />
    <path d="M5.5 11.5a6.5 6.5 0 0 0 13 0M12 18v3" />
  </svg>
);

const Waves = () => (
  <span className="waves" aria-hidden="true">
    <i />
    <i />
    <i />
    <i />
    <i />
  </span>
);

const isWaiting = (mic: Microphone) => mic.state === "asking" || mic.state === "writing";

export function Mic({ mic, disabled }: Props) {
  const t = useTalk();
  if (!mic.possible) return null;
  return (
    <button
      type="button"
      className="second mic"
      data-state={mic.state}
      disabled={isWaiting(mic) || (disabled && mic.state === "off")}
      onClick={mic.tap}
    >
      {mic.state === "listening" ? <Waves /> : <Icon />}
      <span aria-live="polite">{t.mic[mic.state]}</span>
    </button>
  );
}

/** The one big button of the first screen. While we make a plan it only shows that we are busy. */
export function BigMic({ mic, thinking }: { mic: Microphone; thinking: boolean }) {
  const t = useTalk();
  const state = thinking ? "thinking" : mic.state;
  return (
    <button
      type="button"
      className="big-mic"
      data-state={state}
      disabled={thinking || isWaiting(mic)}
      onClick={mic.tap}
    >
      <span className="round">{state === "off" || state === "asking" ? <Icon /> : <Waves />}</span>
      <span aria-live="polite">{state === "off" ? t.mic.start : t.mic[state]}</span>
    </button>
  );
}

/** Under the button: what went wrong, or where your voice goes. `note` says more than that. */
export function MicNote({ mic, note }: Pick<Props, "mic"> & { note?: string }) {
  const t = useTalk();
  if (mic.error) {
    return (
      <p className="mic-note" role="alert">
        {t.say(mic.error)}
      </p>
    );
  }
  if (!mic.possible && !note) return null;
  return <p className="mic-note">{note ?? t.mic.privacy}</p>;
}
