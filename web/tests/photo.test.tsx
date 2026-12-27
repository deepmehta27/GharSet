import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { Ask } from "@/components/Ask";
import { shrink } from "@/lib/photo";

import { later, problem } from "./fakes";

// This needs a real browser. Here every photo is already small.
vi.mock("@/lib/photo", () => ({ shrink: vi.fn() }));

// The microphone has its own tests. One tap here hears this at once.
const microphone = vi.hoisted(() => ({
  possible: false,
  state: "off",
  hears: "",
  cancel: vi.fn(),
}));
vi.mock("@/lib/useMic", () => ({
  useMic: (_: unknown, use: (heard: { text: string; language: null }) => void) => ({
    state: microphone.state,
    error: "",
    possible: microphone.possible,
    tap: () => use({ text: microphone.hears, language: null }),
    cancel: microphone.cancel,
  }),
}));

const LIST = "Sunita 6 baje\nLakshmi 4 baje";
const pass = () => act(async () => {});
const read = (text: string, doubts: string[] = []) => () => Response.json({ text, doubts });

beforeEach(() => {
  let number = 0;
  Object.assign(microphone, { possible: false, state: "off", hears: "Lakshmi 5 baje" });
  vi.mocked(shrink).mockImplementation(async (photo) => photo as Blob);
  URL.createObjectURL = vi.fn(() => `blob:photo-${++number}`);
  URL.revokeObjectURL = vi.fn();
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.clearAllMocks();
});

/** The first screen, with a backend that answers photos one after the other. */
function open(...answers: (() => unknown)[]) {
  const fetch = vi.fn(async (path: string, _init?: RequestInit) =>
    path === "/api/photo" ? answers.shift()!() : new Response("the sample"),
  );
  vi.stubGlobal("fetch", fetch);
  const onAsk = vi.fn();
  const { unmount } = render(
    <Ask helpers={[]} board={{}} busy={false} onAsk={onAsk} onPick={vi.fn()} onHeard={vi.fn()} />,
  );
  // With a microphone the box only opens when there is something in it, or to type.
  if (!screen.queryByRole("textbox")) fireEvent.click(screen.getByRole("button", { name: "Type" }));
  const find = () => screen.getByRole<HTMLTextAreaElement>("textbox");
  const box = { get value() { return find().value; } };
  const type = (value: string) => fireEvent.change(find(), { target: { value } });
  const take = async (name = "list.jpg") => {
    const file = new File(["photo"], name, { type: "image/jpeg" });
    fireEvent.change(screen.getByLabelText("A photo of your list"), { target: { files: [file] } });
    await pass();
  };
  const tap = async (name: string) => {
    fireEvent.click(screen.getByRole("button", { name }));
    await pass();
  };
  const picture = () => screen.queryByAltText("The list you gave me")?.getAttribute("src");
  return { fetch, onAsk, box, type, take, tap, picture, unmount };
}

test("a photo ends up as text to check, next to the photo, and nothing is planned", async () => {
  const doubt = "“Lakshmi 4 baje”: is that 4 or 5?";
  const { fetch, onAsk, box, take, tap, picture } = open(read(LIST, [doubt]));
  await take();
  expect(box.value).toBe(LIST);
  expect(picture()).toBe("blob:photo-1");
  expect(screen.getByRole("alert").textContent).toBe(doubt);
  expect(onAsk).not.toHaveBeenCalled();
  expect(fetch.mock.calls[0][1]).toMatchObject({ headers: { "Content-Type": "image/jpeg" } });
  await tap("Make a plan");
  expect(onAsk).toHaveBeenCalledWith(LIST, undefined);
  expect(picture()).toBeUndefined();
});

test("a photo replaces the photo before it, but never your own words", async () => {
  const { box, type, take } = open(read("one"), read("two"), read("three"));
  await take();
  expect(box.value).toBe("one");
  await take();
  expect(box.value).toBe("two");
  type("two, and Ramesh");
  await take();
  expect(box.value).toBe("two, and Ramesh\nthree");
});

test("what you say about a list goes below it, and the list and the questions stay", async () => {
  microphone.possible = true;
  const { box, type, take, tap, picture } = open(read(LIST, ["is that 4 or 5?"]), read("two"));
  await take();
  await tap("Speak");
  expect(box.value).toBe(`${LIST}\nLakshmi 5 baje`);
  expect(picture()).toBe("blob:photo-1");
  screen.getByText("is that 4 or 5?");
  // Saying it again corrects what you said, not the list.
  microphone.hears = "Lakshmi 4 baje";
  await tap("Speak");
  expect(box.value).toBe(`${LIST}\nLakshmi 4 baje`);
  // They start over without the list.
  type("");
  await tap("Speak");
  expect(box.value).toBe("Lakshmi 4 baje");
  expect(picture()).toBeUndefined();
  await take();
  expect(box.value).toBe("Lakshmi 4 baje\ntwo");
});

test("speaking while a photo is being read loses neither of them", async () => {
  microphone.possible = true;
  const answer = later<Response>();
  const { box, take, tap } = open(answer.wait);
  await take();
  await tap("Speak");
  expect(box.value).toBe("Lakshmi 5 baje");
  await act(async () => answer.finish(Response.json({ text: LIST, doubts: ["is that 4 or 5?"] })));
  expect(box.value).toBe(`Lakshmi 5 baje\n${LIST}`);
  screen.getByText("is that 4 or 5?");
});

test.each(["Photo", "A photo of a handwritten list"])(
  "tapping “%s” turns the microphone off, but keeps what is being written down",
  async (name) => {
    for (const [state, times] of [["listening", 1], ["writing", 0]] as const) {
      Object.assign(microphone, { possible: true, state });
      const { tap, unmount } = open(read(LIST));
      microphone.cancel.mockClear();
      await tap(name);
      expect(microphone.cancel).toHaveBeenCalledTimes(times);
      unmount();
    }
  },
);

test("the Photo button opens what the phone has for photos", async () => {
  const click = vi.spyOn(HTMLInputElement.prototype, "click");
  const { tap } = open();
  await tap("Photo");
  expect(click).toHaveBeenCalledOnce();
  click.mockRestore();
});

test("while a photo is being read, the button says so", async () => {
  const answer = later<Response>();
  const { take, box } = open(answer.wait);
  await take();
  const button = screen.getByRole<HTMLButtonElement>("button", { name: "Reading" });
  expect(button.disabled).toBe(true);
  screen.getByText("Reading your list twice, to be sure");
  await act(async () => answer.finish(Response.json({ text: LIST, doubts: [] })));
  screen.getByRole("button", { name: "Photo" });
  screen.getByText("Is this what it says? If not, change it in the box.");
  expect(box.value).toBe(LIST);
});

test("a photo that can't be read says why, and you can try again", async () => {
  const { box, type, take } = open(problem(409, "I can't find any writing."), read(LIST));
  type("mine");
  await take();
  expect(screen.getByRole("alert").textContent).toBe("I can't find any writing.");
  expect(box.value).toBe("mine");
  type("");
  await take();
  expect(screen.queryByRole("alert")).toBeNull();
  expect(box.value).toBe(LIST);
});

test("something that is not a photo is never sent", async () => {
  vi.mocked(shrink).mockRejectedValue(new Error("I can't open that photo."));
  const { fetch, take } = open();
  await take("notes.pdf");
  expect(screen.getByRole("alert").textContent).toBe("I can't open that photo.");
  expect(fetch).not.toHaveBeenCalled();
});

test("an answer about a photo that was dropped never comes back", async () => {
  const slow = later<Response>();
  const { box, take, tap, unmount } = open(slow.wait, read("two"));
  await take();
  await tap("Kal 4 log dinner pe hain, Sunita ko bol do 6 baje aaye");
  await take();
  await act(async () => slow.finish(Response.json({ text: "one", doubts: ["old"] })));
  expect(box.value).toBe("two");
  expect(screen.queryByText("old")).toBeNull();
  unmount();
  // Every photo we kept for the screen is let go.
  expect(vi.mocked(URL.revokeObjectURL).mock.calls.flat()).toEqual(
    expect.arrayContaining(["blob:photo-1", "blob:photo-2"]),
  );
});

test("the sample list is read like any other photo", async () => {
  const { fetch, box, tap } = open(read(LIST));
  await tap("A photo of a handwritten list");
  expect(fetch.mock.calls.map(([path]) => path).at(-1)).toBe("/api/photo");
  expect(box.value).toBe(LIST);
});

test("without a microphone you still read where a photo goes", () => {
  open();
  expect(screen.queryByRole("button", { name: "Speak" })).toBeNull();
  screen.getByText(/Sarvam keeps a photo for up to 8 days/);
});
