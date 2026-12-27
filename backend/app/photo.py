"""A photo of a handwritten list, for people who keep one on the fridge.

Two readers that work in different ways read the photo at the same time: Document AI and Gemma 4.
A 4 that is read as a 5 sends the cook at the wrong hour, and nobody would notice. So plain code
compares every number, and where they differ we ask the user. What we read only ends up in the
request box, where the user checks it. Nothing is planned or called from a photo.
"""

import asyncio
import html
import re
from collections.abc import Awaitable
from difflib import SequenceMatcher
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel

from app.limits import Limits, get_limits, limit_changes, read_short
from app.sarvam import Sarvam, SarvamError, get_sarvam
from app.task import TaskError

router = APIRouter(prefix="/api", dependencies=[Depends(limit_changes)])

# The app makes every photo smaller before it sends it.
MAX_BYTES = 1_500_000
# What the request box takes.
MAX_TEXT = 400
# Normally about 2 seconds. After this we go on with the reader that did answer.
READ_SECONDS = 15
# Below this the two texts are not the same list any more.
SAME_LIST = 0.6

ONE_READER = "Only one of my two readers could read this. Please check every time."
VERY_DIFFERENT = "My two readers saw very different things. Please check every word."
OTHER_NUMBERS = "My two readers saw different numbers. Please check every time."
TOO_LONG = "Your list is long, so I only took the first part."

NUMBER = re.compile(r"\d+(?:[:.]\d+)?")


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


def tidy(text: str) -> list[str]:
    """Only the lines with something on them. Document AI writes a table as HTML."""
    text = re.sub(r"</tr>|<br\s*/?>", "\n", text)
    text = html.unescape(re.sub(r"</?[a-zA-Z][^<>]*>", " ", text))
    lines = [" ".join(line.split()) for line in text.splitlines()]
    return [line for line in lines if any(sign.isalnum() for sign in line)]


def compare(page: list[str], copy: list[str]) -> list[str]:
    """What the user should look at. The text itself comes from the first reader."""
    if SequenceMatcher(None, _letters(page), _letters(copy)).ratio() < SAME_LIST:
        return [VERY_DIFFERENT]
    if len(page) != len(copy):
        same = _numbers(" ".join(page)) == _numbers(" ".join(copy))
        return [] if same else [OTHER_NUMBERS]
    doubts = []
    for line, other in zip(page, copy, strict=True):
        ours, theirs = _numbers(line), _numbers(other)
        if len(ours) != len(theirs):
            doubts.append(f"Please check the numbers in “{line}”.")
        else:
            pairs = zip(ours, theirs, strict=True)
            doubts += [f"“{line}”: is that {a} or {b}?" for a, b in pairs if a != b]
    return doubts


def _letters(lines: list[str]) -> str:
    return "".join(sign for sign in " ".join(lines).casefold() if sign.isalnum())


def _numbers(text: str) -> list[str]:
    """ "7.30" and "७:३०" are the same time."""
    found = (number.replace(".", ":") for number in NUMBER.findall(text))
    return ["".join(str(int(s)) if s.isdigit() else s for s in number) for number in found]
