import type { useMic } from "@/lib/useMic";

const WORDS = {
  off: "Speak",
  asking: "Allow the microphone",
  listening: "Listening. Just talk",
  writing: "Writing it down",
};

interface Props {
  mic: ReturnType<typeof useMic>;
  disabled: boolean;
}

export function Mic({ mic, disabled }: Props) {
  if (!mic.possible) return null;
  const waiting = mic.state === "asking" || mic.state === "writing";
  return (
    <button
      type="button"
      className="second mic"
      data-state={mic.state}
      disabled={waiting || (disabled && mic.state === "off")}
      onClick={mic.tap}
    >
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <rect x="9" y="3" width="6" height="11" rx="3" />
        <path d="M5.5 11.5a6.5 6.5 0 0 0 13 0M12 18v3" />
      </svg>
      <span aria-live="polite">{WORDS[mic.state]}</span>
    </button>
  );
}

/** Under the button: what went wrong, or where your voice goes. `note` says more than that. */
export function MicNote({ mic, note }: Pick<Props, "mic"> & { note?: string }) {
  if (mic.error) {
    return (
      <p className="mic-note" role="alert">
        {mic.error}
      </p>
    );
  }
  if (!mic.possible && !note) return null;
  return (
    <p className="mic-note">
      {note ?? "Your voice goes to Sarvam to be written down. We don't keep it."}
    </p>
  );
}
