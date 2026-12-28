import { readFileSync, statSync } from "node:fs";

import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { ASKED_IN, AskFirst } from "@/components/AskFirst";
import { TALK, TalkProvider } from "@/lib/talk";

class Player {
  static all: Player[] = [];
  static refuses = false;
  on = false;
  onended = () => {};
  constructor(readonly src: string) {
    Player.all.push(this);
  }
  play = async () => {
    if (Player.refuses) throw new Error("NotAllowedError");
    this.on = true;
  };
  pause = () => void (this.on = false);
}
const on = () => Player.all.filter((player) => player.on).map((player) => player.src);
const card = (listening = false) => (
  <TalkProvider value={TALK.English}>
    <AskFirst listening={listening} />
  </TalkProvider>
);
const tap = (name: string) => act(async () => void fireEvent.click(screen.getByRole("button", { name })));
/** The name of every file the browser was told to save. */
let saved: string[];

beforeEach(() => {
  Player.all = [];
  Player.refuses = false;
  saved = [];
  vi.stubGlobal("Audio", Player);
  vi.stubGlobal("fetch", async () => new Response("sound"));
  vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(function (this: HTMLAnchorElement) {
    saved.push(`${this.getAttribute("href")} ${this.download}`);
  });
});
afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  Object.assign(navigator, { canShare: undefined, share: undefined });
});

test("every recording is there, and small enough for a phone", () => {
  for (const language of ASKED_IN) {
    const { size } = statSync(`public/ask/${language.toLowerCase()}.m4a`);
    expect(size).toBeGreaterThan(20_000);
    expect(size).toBeLessThan(200_000);
  }
});

test("one message plays at a time, and a second tap stops it", async () => {
  render(card());
  await tap("Play मराठी");
  expect(on()).toEqual(["/ask/marathi.m4a"]);
  await tap("Play हिन्दी");
  expect(on()).toEqual(["/ask/hindi.m4a"]);
  await tap("Stop हिन्दी");
  expect(on()).toEqual([]);
  await tap("Play ಕನ್ನಡ");
  act(() => Player.all.at(-1)!.onended());
  screen.getByRole("button", { name: "Play ಕನ್ನಡ" });
});

test("it stops when the microphone opens and when they leave", async () => {
  const { rerender, unmount } = render(card());
  await tap("Play मराठी");
  rerender(card(true));
  expect(on()).toEqual([]);
  await tap("Play मराठी");
  expect(on()).toEqual([]);
  rerender(card());
  await tap("Play मराठी");
  unmount();
  expect(on()).toEqual([]);
});

test("if it can't play, the button doesn't pretend", async () => {
  Player.refuses = true;
  render(card());
  await tap("Play मराठी");
  screen.getByRole("button", { name: "Play मराठी" });
});

test("a phone can send it, and closing the list of apps saves nothing", async () => {
  // Chrome only says no in `share`. These are the sounds on its list.
  const share = vi.fn(async ({ files }: ShareData) => {
    if (!/^audio\/(flac|mp3|mpeg|ogg|wav|webm|x-m4a)$/.test(files![0].type)) throw new Error("NotAllowedError");
  });
  Object.assign(navigator, { canShare: () => true, share });
  render(card());
  await tap("Send मराठी");
  expect(saved).toEqual([]);
  expect(share.mock.calls[0][0].files![0].name).toBe("gharset-marathi.m4a");
  share.mockRejectedValueOnce(Object.assign(new Error(), { name: "AbortError" }));
  await tap("Send मराठी");
  expect(saved).toEqual([]);
});

test("a browser that can't send it saves it", async () => {
  render(card());
  await tap("Send ಕನ್ನಡ");
  Object.assign(navigator, { canShare: () => true, share: vi.fn().mockRejectedValue(new Error("no")) });
  await tap("Send मराठी");
  expect(saved).toEqual(["/ask/kannada.m4a gharset-kannada.m4a", "/ask/marathi.m4a gharset-marathi.m4a"]);
});

test("the screen shows every word they hear", () => {
  const script = readFileSync("../backend/scripts/dub_ask.py", "utf8");
  const heard = [...script.match(/ASK = \(([^)]*)\)/)![1].matchAll(/"([^"]*)"/g)].map((part) => part[1]).join("");
  expect(TALK.Hindi.askFirst.means).toBe(`“${heard}”`);
  expect(TALK.English.askFirst.means).toMatch(/recorded and written down/);
});
