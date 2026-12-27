"""A photo of a handwritten list, for people who keep one on the fridge.

Two readers that work in different ways read the photo at the same time: Document AI and Gemma 4.
A 4 that is read as a 5 sends the cook at the wrong hour, and nobody would notice. The same goes for
a "saadhe" that is overlooked. So plain code compares every word, and where they differ we ask the
user. What we read only ends up in the request box, where the user checks it. Nothing is planned or
called from a photo.
"""

import asyncio
import html
import logging
import re
import unicodedata
from collections.abc import Awaitable
from difflib import SequenceMatcher
from typing import Annotated, NamedTuple

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel

from app.limits import Limits, get_limits, limit_changes, read_short
from app.sarvam import Sarvam, SarvamError, get_sarvam
from app.task import TaskError

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api", dependencies=[Depends(limit_changes)])

# The app makes every photo smaller before it sends it.
MAX_BYTES = 1_500_000
# What the request box takes.
MAX_TEXT = 400
# Normally about 2 seconds. After this we go on with the reader that did answer.
READ_SECONDS = 15
# Below this the two texts are not the same list any more.
SAME_LIST = 0.6
# From here on, two words are one word in another spelling. Lower, and in Tamil "morning" and
# "evening" would be the same, because only one letter is different.
SAME_WORD = 0.9
# More questions than this and nobody reads them.
MOST_DOUBTS = 4

ONE_READER = "Only one of my two readers could read this. Please check every day and time."
VERY_DIFFERENT = "My two readers saw very different things. Please check every word."
TOO_LONG = "Your list is long, so I only took the first part."

# "6½" and "6baje" are two words. "7.30" is one, and so is "p.m." without its dots.
WORD = re.compile(r"\d+(?:[:.]\d+)?|[^\d\s:]+")
DOT = re.compile(r"(?<!\d)\.|\.(?!\d)")
# "1. Sunita" or "2) Lakshmi". Some readers leave the number out.
NUMBERED = re.compile(r"\s*(\d{1,2})[.)]\s+")
# The dot under a letter, in the five scripts that have one. Many people leave it out.
NUKTA = dict.fromkeys(map(ord, "\u093c\u09bc\u0a3c\u0abc\u0b3c"))


class PhotoList(BaseModel):
    text: str
    # What the user should look at, because our two readers don't agree.
    doubts: list[str]


@router.post("/photo")
async def read_photo(
    request: Request,
    sarvam: Annotated[Sarvam, Depends(get_sarvam)],
    limits: Annotated[Limits, Depends(get_limits)],
) -> PhotoList:
    photo = await read_short(request, MAX_BYTES, "That photo is too big. Please try another one.")
    kind = request.headers.get("content-type", "")
    if kind != "image/jpeg" or not photo.startswith(b"\xff\xd8\xff"):
        raise TaskError("I can't open that photo. Please try another one.")
    await limits.one_photo()
    return await read_list(sarvam, photo)


async def read_list(sarvam: Sarvam, photo: bytes) -> PhotoList:
    page, copy = await asyncio.gather(
        _in_time(sarvam.read_page(photo)), _in_time(sarvam.copy_photo(photo))
    )
    if isinstance(page, SarvamError) and isinstance(copy, SarvamError):
        raise page
    read = [tidy(text) for text in (page, copy) if isinstance(text, str)]
    lines = next((lines for lines in read if lines), None)
    if not lines:
        raise TaskError("I can't find any writing in that photo. Please try again, or type it.")
    agreed = len(read) == 2 and all(read)
    doubts = compare(*read) if agreed else [ONE_READER]
    text = "\n".join(lines)
    if len(text) > MAX_TEXT:
        # Up to the last line that fits, so no time is cut off in the middle.
        text = text[: MAX_TEXT + 1].rpartition("\n")[0] or text[:MAX_TEXT]
        doubts = [TOO_LONG, *doubts]
    return PhotoList(text=text, doubts=doubts)


async def _in_time(reader: Awaitable[str]) -> str | SarvamError:
    try:
        async with asyncio.timeout(READ_SECONDS):
            return await reader
    except TimeoutError:
        return SarvamError("Reading the photo took too long. Please try again, or type it.")
    except SarvamError as error:
        return error
    except Exception as error:  # noqa: BLE001
        # An answer we didn't expect. The other reader may still be fine.
        log.warning("A reader failed: %s", type(error).__name__)
        return SarvamError("Sarvam could not read that photo. Please try again, or type it.")


def tidy(text: str) -> list[str]:
    """Only the lines with something on them. Document AI writes a table as HTML."""
    text = re.sub(r"</tr>|<br\s*/?>", "\n", text)
    text = html.unescape(re.sub(r"</?[a-zA-Z][^<>]*>", " ", text))
    lines = [" ".join(line.split()) for line in text.splitlines()]
    return [line for line in lines if any(sign.isalnum() for sign in line)]


class Word(NamedTuple):
    shown: str
    line: str
    # The same for every way to write it.
    plain: str


def compare(page: list[str], copy: list[str]) -> list[str]:
    """What the user should look at. The text itself comes from the first reader."""
    if SequenceMatcher(None, _letters(page), _letters(copy)).ratio() < SAME_LIST:
        return [VERY_DIFFERENT]
    ours, theirs = _words(page), _words(copy)
    plain = [[word.plain for word in words] for words in (ours, theirs)]
    doubts = []
    for kind, a, b, c, d in SequenceMatcher(None, *plain, autojunk=False).get_opcodes():
        if kind != "equal":
            doubts += _ask(_only_in(ours[a:b], theirs[c:d]), _only_in(theirs[c:d], ours[a:b]))
    doubts = list(dict.fromkeys(doubts))
    return doubts if len(doubts) <= MOST_DOUBTS else [VERY_DIFFERENT]


def _ask(ours: list[Word], theirs: list[Word]) -> list[str]:
    numbers = any(word.plain[0].isdigit() for word in ours)
    if not numbers and "".join(w.plain for w in ours) == "".join(w.plain for w in theirs):
        return []  # Nothing left, or only another space. But "1 1" is not "11".
    if len(ours) == len(theirs):
        pairs = zip(ours, theirs, strict=True)
        return [f"“{our.line}”: is that {our.shown} or {their.shown}?" for our, their in pairs]
    # One of them saw something that the other didn't.
    return [
        f"“{words[0].line}”: does it say “{' '.join(word.shown for word in words)}”?"
        for words in (ours, theirs)
        if words
    ]


def _only_in(words: list[Word], others: list[Word]) -> list[Word]:
    return [word for word in words if not any(_same(word.plain, other.plain) for other in others)]


def _same(word: str, other: str) -> bool:
    if word[0].isdigit() or word[0] != other[0]:  # Also "aathbaje" and "saathbaje", 8 and 7.
        return word == other
    return SequenceMatcher(None, word, other).ratio() >= SAME_WORD


def _words(lines: list[str]) -> list[Word]:
    words = []
    count = 1
    for line in lines:
        text = line
        # Only if they really count up. "6. Sunita" may well be a time.
        if (numbered := NUMBERED.match(line)) and int(numbered[1]) == count:
            text = line[numbered.end() :]
            count += 1
        for word in WORD.findall(DOT.sub("", _without_signs(text))):
            words.append(Word(_number(word) or word, line, _number(word) or _spelling(word)))
    return words


def _without_signs(line: str) -> str:
    """Vowel signs belong to the word, commas and dashes don't."""
    return "".join(
        sign if unicodedata.category(sign)[0] in "LMN" or sign in ":." else " " for sign in line
    )


def _spelling(word: str) -> str:
    return unicodedata.normalize("NFD", word.casefold()).translate(NUKTA)


def _number(text: str) -> str:
    """ "7.30" and "७:३०" are the same time, and so are "06:00" and "6". Empty if it is a word."""
    hour, _, minute = text.replace(".", ":").partition(":")
    if not hour.isdecimal():
        return ""
    minute = "".join(str(int(digit)) for digit in minute)
    return f"{int(hour)}:{minute}" if minute.strip("0") else str(int(hour))


def _letters(lines: list[str]) -> str:
    return "".join(sign for sign in " ".join(lines).casefold() if sign.isalnum())
