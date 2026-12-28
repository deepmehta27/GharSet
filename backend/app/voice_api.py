"""Hearing and speaking in the demo.

Speech costs credits, so nobody can make us say their own text. We only speak the lines that
belong to a call, and our own sentences about how it went. Recordings go to Sarvam to be written down. We never keep them.
"""

import re
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel

from app.answers import is_yes
from app.demo import scripted_reply
from app.household import DEMO_HELPERS, LISTENERS, Home
from app.limits import Limits, get_limits, limit_changes, read_short
from app.listener import language_heard
from app.phone import get_home
from app.results import NAMES
from app.sarvam import RUPEES_PER_MINUTE, Sarvam, get_sarvam
from app.task import Action, Call, Task, TaskError, find_call, next_backup, time_in_question
from app.tasks_api import StoreDep
from app.voice import CALLER, RESULT_VOICES, say, voice_of

router = APIRouter(prefix="/api", dependencies=[Depends(limit_changes)])

LimitsDep = Annotated[Limits, Depends(get_limits)]
SarvamDep = Annotated[Sarvam, Depends(get_sarvam)]

# What browsers record.
KINDS = {"audio/webm", "audio/mp4", "audio/ogg", "audio/mpeg", "audio/wav"}
# The app stops after 15 seconds, but someone could send a longer recording without it. Sarvam
# refuses anything over 30, so we count every recording as that long.
LISTEN_SECONDS = 30
MAX_BYTES = 1_000_000
MAX_TEXT = 400


class Line(BaseModel):
    line: Literal["question", "reply"]


_READS = re.compile(
    r"(\d ?|(?:एक|दोन|तीन|चार|पाच|सहा|सात|आठ|नऊ|दहा|अकरा|बारा) )वाचता(?![\u0900-\u097f])"
)


class ResultRequest(BaseModel):
    language: Literal[*LISTENERS]


class Heard(BaseModel):
    text: str


class HeardRequest(Heard):
    # What the user spoke. Nothing if we don't know it, or can't speak it.
    language: str | None


@router.post("/tasks/{task_id}/calls/{call_id}/voice")
async def speak_line(
    task_id: str, call_id: str, body: Line, store: StoreDep, sarvam: SarvamDep, limits: LimitsDep
) -> Response:
    call = _simulated(find_call(await store.get(task_id), call_id))
    helper = call.helper
    text, voice = call.question, CALLER[helper.language]
    if body.line == "reply":
        text, voice = scripted_reply(helper, call.planned_for)[0], voice_of(helper)
        if call.reply != text:
            raise TaskError("I only speak the scripted answers.")
    return Response(
        await say(sarvam, limits, text, helper.language, voice), media_type="audio/mpeg"
    )


class HeardAnswer(Heard):
    yes: bool


@router.post("/tasks/{task_id}/voice")
async def speak_result(
    task_id: str, body: ResultRequest, store: StoreDep, sarvam: SarvamDep, limits: LimitsDep
) -> Response:
    """How the last call went and what we ask next, for someone who listens instead of reads."""
    task = await store.get(task_id)
    if body.language not in task.says:
        raise TaskError("There is no result to tell yet.")
    text, voice = task.says[body.language], RESULT_VOICES[body.language]
    return Response(await say(sarvam, limits, text, body.language, voice), media_type="audio/mpeg")


@router.post("/tasks/{task_id}/listen")
async def hear_answer(
    task_id: str, request: Request, store: StoreDep, sarvam: SarvamDep, limits: LimitsDep
) -> HeardAnswer:
    """What the user says to "Is that OK?" or "Should I call Rekha?". This changes nothing. For a yes the app then presses the
    button for them, with the version they were looking at, so all the rules for buttons count."""
    task = await store.get(task_id)
    if not task.can_say_yes:
        raise TaskError("Please tap a button for this.")
    audio, kind = await _recording(request)
    await limits.spend_on_voice(LISTEN_SECONDS / 60 * RUPEES_PER_MINUTE)
    said = _heard(await sarvam.hear(audio, kind)).text
    return HeardAnswer(text=said, yes=is_yes(said, time_in_question(task), _who_to_call(task)))


@router.post("/tasks/{task_id}/calls/{call_id}/listen")
async def hear_reply(
    task_id: str,
    call_id: str,
    request: Request,
    store: StoreDep,
    sarvam: SarvamDep,
    limits: LimitsDep,
) -> Heard:
    """What the user said while playing the helper. It is judged in the next step."""
    if _simulated(find_call(await store.get(task_id), call_id)).ended_at:
        raise TaskError("This call is already over.")
    audio, kind = await _recording(request)
    await limits.spend_on_voice(LISTEN_SECONDS / 60 * RUPEES_PER_MINUTE)
    return _heard(_o_clock(await sarvam.hear(audio, kind)))


@router.post("/listen")
async def hear_request(
    request: Request,
    sarvam: SarvamDep,
    limits: LimitsDep,
    home: Annotated[Home, Depends(get_home)],
) -> HeardRequest:
    """Who should come, and when. The user sees the text before anything happens with it."""
    audio, kind = await _recording(request)
    await limits.spend_on_voice(LISTEN_SECONDS / 60 * RUPEES_PER_MINUTE)
    text, code = await sarvam.take_dictation(audio, kind, [h.name for h in home.helpers])
    return HeardRequest(text=_heard(text).text, language=language_heard(code))


def _who_to_call(task: Task) -> tuple[str, ...]:
    """The name of the helper a yes would call, in every script. Nothing if it books someone."""
    if not task.yes_calls:
        return ()
    asks_backup = task.options[0].action == Action.CALL_BACKUP
    helper = next_backup(task, DEMO_HELPERS) if asks_backup else task.calls[-1].helper
    return tuple({names[helper.id] for names in NAMES.values()}) if helper else ()


def _simulated(call: Call) -> Call:
    if not call.simulated:
        raise TaskError("This is a real call.")
    return call


async def _recording(request: Request) -> tuple[bytes, str]:
    kind = request.headers.get("content-type", "").split(";")[0].strip().lower()
    if kind not in KINDS:
        raise TaskError("I can't play that recording. Please type it instead.")
    audio = await read_short(request, MAX_BYTES, "That was too long. Please keep it short.")
    if not audio:
        raise TaskError("I didn't hear anything. Please try again, or type it.")
    return audio, kind


def _o_clock(text: str) -> str:
    """Saaras wrote "8 वाचता येते" ("reads") for "8 वाजता येते". After a number it is always the time."""
    return _READS.sub(r"\1वाजता", text)


def _heard(text: str) -> Heard:
    if not text:
        raise TaskError("I didn't hear anything. Please try again, or type it.")
    return Heard(text=text[:MAX_TEXT])
