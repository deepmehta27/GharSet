/** Works out from the loudness of the microphone when someone has finished talking. */

/** How often it wants to know the loudness. */
export const TICK_MS = 50;
const ticks = (ms: number) => ms / TICK_MS;

// Nobody pauses this long inside "haan, 6 baje".
const PAUSE = ticks(1500);
// Shorter sounds are a click or a cough.
const SHORTEST = ticks(200);
// After this much quiet the next sound counts from zero, so clicks never add up to talking.
const GAP = ticks(150);
// The quietest moment of this long is how the room sounds. Speech always has short gaps.
const ROOM = ticks(2000);
const LOUDER_THAN_ROOM = 3;
const QUIET = 0.01;

export type Speech = "waiting" | "talking" | "done";

export function followSpeech(): (loudness: number) => Speech {
  const recent: number[] = [];
  let loud = 0;
  let silent = 0;
  return (loudness) => {
    recent.push(loudness);
    if (recent.length > ROOM) recent.shift();
    if (loudness > Math.max(QUIET, Math.min(...recent) * LOUDER_THAN_ROOM)) {
      loud++;
      silent = 0;
    } else {
      silent++;
      if (loud < SHORTEST && silent >= GAP) loud = 0;
    }
    if (loud < SHORTEST) return "waiting";
    return silent < PAUSE ? "talking" : "done";
  };
}
