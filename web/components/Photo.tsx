import { useRef } from "react";

import type { usePhoto } from "@/lib/usePhoto";

interface Props {
  photo: ReturnType<typeof usePhoto>;
  disabled: boolean;
}

/** On a phone this asks if you want to take a photo or pick one. */
export function PhotoButton({ photo, disabled, onOpen }: Props & { onOpen: () => void }) {
  const input = useRef<HTMLInputElement>(null);
  return (
    <>
      <input
        ref={input}
        type="file"
        accept="image/*"
        aria-label="A photo of your list"
        hidden
        onChange={({ target }) => {
          const [file] = target.files ?? [];
          if (file) void photo.read(() => file);
          // So the same photo can be picked again.
          target.value = "";
        }}
      />
      <button
        type="button"
        className="second mic"
        disabled={disabled || photo.reading}
        aria-busy={photo.reading}
        onClick={() => {
          onOpen();
          input.current?.click();
        }}
      >
        <svg viewBox="0 0 24 24" aria-hidden="true">
          <path d="M4 8h3l1.5-2.5h7L17 8h3v11H4z" />
          <circle cx="12" cy="13" r="3.4" />
        </svg>
        <span aria-live="polite">{photo.reading ? "Reading" : "Photo"}</span>
      </button>
    </>
  );
}

/** The photo next to what we read, so the user can compare them. */
export function PhotoCheck({ photo }: Pick<Props, "photo">) {
  const { picture, doubts, reading, error } = photo;
  if (!picture && !error) return null;
  return (
    <div className="photo">
      {picture && <img src={picture} alt="The list you gave me" />}
      <div>
        {error ? (
          <p role="alert">{error}</p>
        ) : (
          <p aria-live="polite">{reading ? "Reading your list twice, to be sure" : "Is this what it says? If not, change it in the box."}</p>
        )}
        {doubts.length > 0 && (
          <ul className="notes ask-you" role="alert">
            {doubts.map((doubt) => (
              <li key={doubt}>{doubt}</li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}
