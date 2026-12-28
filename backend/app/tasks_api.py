"""The task endpoints: approve a plan, press a button, and play the helper in a simulated call or
find out how a real one went."""

import asyncio
import logging
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from datetime import date, datetime, time, timedelta
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends
from psycopg import Error
from pydantic import BaseModel, Field, field_validator

from app.demo import saved_verdict, scripted_meaning_hi, scripted_reply
from app.household import DEMO_HOME, Helper, Home, Language
from app.limits import Limits, get_limits, get_store, limit_changes
from app.meanings import our_meaning
from app.phone import NotPlaced, Phone, Unsure, get_home, get_phone
from app.phrases import opening_line
from app.plan import LONGEST_OCCASION, MOST_PEOPLE
from app.results import results_of
from app.sarvam import RUPEES_PER_CHARACTER, Sarvam, SarvamError, get_sarvam
from app.store import Store
from app.task import (
    Action,
    Call,
    CallResult,
    Task,
    TaskError,
    act,
    find_call,
    finish_call,
    new_task,
    offered_before,
)
from app.text import Text
from app.verdict import Outcome, Verdict, judge_reply
from app.when import now_ist

log = logging.getLogger("gharset.tasks")
router = APIRouter(prefix="/api/tasks")

StoreDep = Annotated[Store, Depends(get_store)]
SarvamDep = Annotated[Sarvam, Depends(get_sarvam)]
LimitsDep = Annotated[Limits, Depends(get_limits)]
HomeDep = Annotated[Home, Depends(get_home)]
PhoneDep = Annotated[Phone | None, Depends(get_phone)]
Now = Annotated[datetime, Depends(now_ist)]

# Normally a few seconds. After this we give up, so the user is never left waiting.
JUDGE_SECONDS = 60
# While judging, the server says "still here" this often. If it goes quiet for longer than
# QUIET_LIMIT it has stopped halfway, and the reply can be sent again.
STILL_HERE_SECONDS = 5
# The verdict doesn't wait longer than this for the English version.
TRANSLATE_SECONDS = 3
QUIET_LIMIT = timedelta(seconds=20)
# A real call: it rings, they talk for 2 minutes at most, and Sarvam needs a moment to write it down.
# After this we say that we don't know.
REAL_CALL_LIMIT = timedelta(minutes=6)


class TaskRequest(BaseModel):
    """The plan after the user checked it. They may have changed any of it."""

    # The app picks this. If it never hears back and sends the plan again, it gets the same task,
    # so the helper is never called twice for one approval.
    id: UUID = Field(default_factory=uuid4)
    helper_id: Text
    # Leave it out to use the language in the helper's own details.
    language: Language | None = None
    day: date
    # Indian time, for example 18:00
    arrive_at: time
    occasion: Text | None = Field(default=None, max_length=LONGEST_OCCASION)
    people: int | None = Field(default=None, ge=1, le=MOST_PEOPLE)
    message: Text = Field(default="", max_length=300)

    @field_validator("arrive_at")
    @classmethod
    def plain_indian_time(cls, value: time) -> time:
        if value.tzinfo:
            raise ValueError("Send Indian time without a timezone")
        return value.replace(second=0, microsecond=0)


class ActionRequest(BaseModel):
    action: Action
    version: int


class SimulatedCall(BaseModel):
    """How the simulated call went. Leave `reply` out to use the helper's scripted line."""

    result: CallResult = CallResult.CONNECTED
    reply: Text | None = Field(default=None, min_length=1, max_length=400)


@router.post("", status_code=201, dependencies=[Depends(limit_changes)])
async def create_task(body: TaskRequest, store: StoreDep, home: HomeDep, now: Now) -> Task:
    helper = next((h for h in home.helpers if h.id == body.helper_id), None)
    if helper is None:
        raise TaskError("That helper is not in your list.")
    if body.language:
        helper = helper.model_copy(update={"language": body.language})
    details = body.model_dump(exclude={"id", "helper_id", "language"})
    task = Task(id=body.id.hex, simulated=not helper.real, helper=helper, **details)
    return await store.add(new_task(task, now))


@router.get("/{task_id}")
async def read_task(task_id: str, store: StoreDep, now: Now) -> Task:
    task = await store.get(task_id)
    for call in task.calls:
        if call.replied_at and not call.ended_at and not is_judging(call, now):
            # Nobody is judging this reply any more, so the web app can stop waiting for it.
            call.reply = call.reply_en = call.reply_hi = call.replied_at = None
    return task


@router.post("/{task_id}/actions", dependencies=[Depends(limit_changes)])
async def press_button(
    task_id: str, body: ActionRequest, store: StoreDep, home: HomeDep, phone: PhoneDep, now: Now
) -> Task:
    blocked = await store.not_to_call(home.id)
    async with store.change(task_id) as task:
        helpers = _helpers(task, home, blocked)
        call = act(task, body.action, body.version, helpers, now)
        task.says = results_of(task, helpers, now.date())
        if call:
            if not call.simulated and phone is None:
                raise TaskError("Real calls only work on the owner's computer.")
            helper, planned, today = call.helper, call.planned_for, now.date()
            # Only if they heard us before. A call nobody picked up starts from the beginning.
            again = any(
                other.helper.id == helper.id and other.result == CallResult.CONNECTED
                for other in task.calls
                if other is not call
            )
            for language, field in [(helper.language, "question"), ("English", "question_en")]:
                owner = _home(task, home).owner
                line = opening_line(language, helper.name, owner, planned, today, again)
                setattr(call, field, line)
    # Only now, when the call is saved. So a second tap can never ring a second time.
    if call and not call.simulated:
        return await _ring(store, phone, home, task_id, call, now)
    return task


async def _ring(
    store: Store, phone: Phone, home: Home, task_id: str, call: Call, now: datetime
) -> Task:
    try:
        attempt_id = await phone.ring(call)
    except NotPlaced:
        return await record_result(store, home, task_id, call, CallResult.FAILED, None, now)
    except Unsure:
        return await record_result(store, home, task_id, call, CallResult.UNKNOWN, None, now)
    async with store.change(task_id) as task:
        find_call(task, call.id).attempt_id = attempt_id
    return task


@router.post("/{task_id}/calls/{call_id}/result", dependencies=[Depends(limit_changes)])
async def how_it_went(
    task_id: str,
    call_id: str,
    store: StoreDep,
    sarvam: SarvamDep,
    limits: LimitsDep,
    home: HomeDep,
    phone: PhoneDep,
    now: Now,
) -> Task:
    """The web app asks this every few seconds during a real call, until it is over. First it gets
    what they said, so the user can already read that. When it asks again, we judge it."""
    task = await store.get(task_id)
    call = find_call(task, call_id)
    if call.simulated or phone is None:
        raise TaskError("This is a simulated call." if call.simulated else "I can't ask from here.")
    if call.ended_at:
        return task
    if call.reply is None:
        return await _hear_the_end(store, phone, home, task, call, now)

    async with store.change(task_id) as task:
        call = find_call(task, call_id)
        # Another tab asked at the same moment. Don't pay twice. And if judging just failed, the
        # reply is gone, and the next question brings it back.
        if call.ended_at or is_judging(call, now) or call.reply is None:
            return task
        said_before = offered_before(task, call)
        call.replied_at = now
    return await judge_call(store, sarvam, limits, home, task_id, call, True, said_before, now)


async def _hear_the_end(
    store: Store, phone: Phone, home: Home, task: Task, call: Call, now: datetime
) -> Task:
    """Is the call over, and what did they say?"""
    ended = await phone.ended(call, now) if call.attempt_id else None
    if ended is None:
        if now - call.started_at < REAL_CALL_LIMIT:
            return task
        return await record_result(store, home, task.id, call, CallResult.UNKNOWN, None, now)
    if ended.result != CallResult.CONNECTED:
        return await record_result(store, home, task.id, call, ended.result, None, now)
    if not ended.reply:
        # They picked up and said nothing. That is not a no, and surely not a yes.
        reason = "They picked up, but I didn't hear an answer."
        silent = Verdict(outcome=Outcome.UNCLEAR, reason=reason, checks=[], probabilities={})
        return await record_result(store, home, task.id, call, ended.result, silent, now)
    async with store.change(task.id) as latest:
        call = find_call(latest, call.id)
        if not call.ended_at and call.reply is None:
            call.reply = ended.reply
    return latest


@router.post("/{task_id}/calls/{call_id}/simulate", dependencies=[Depends(limit_changes)])
async def simulate_call(
    task_id: str,
    call_id: str,
    body: SimulatedCall,
    store: StoreDep,
    sarvam: SarvamDep,
    limits: LimitsDep,
    home: HomeDep,
    now: Now,
) -> Task:
    async with store.change(task_id) as task:
        call = find_call(task, call_id)
        if not call.simulated:
            raise TaskError("This is a real call.")
        said_before = offered_before(task, call)
        # Already finished, or another request is judging it right now. Don't pay twice.
        if call.ended_at or is_judging(call, now):
            return task
        if body.result == CallResult.CONNECTED:
            call.reply, call.reply_en, call.replied_at = body.reply, None, now
            call.reply_hi, call.translated_hi = None, False
            if body.reply is None:
                call.reply, call.reply_en = scripted_reply(call.helper, call.planned_for)
                call.reply_hi = scripted_meaning_hi(call.helper, call.planned_for)

    if body.result != CallResult.CONNECTED:
        return await record_result(store, home, task_id, call, body.result, None, now)
    theirs = body.reply is not None
    return await judge_call(store, sarvam, limits, home, task_id, call, theirs, said_before, now)


async def judge_call(
    store: Store,
    sarvam: Sarvam,
    limits: Limits,
    home: Home,
    task_id: str,
    call: Call,
    theirs: bool,
    said_before: bool,
    now: datetime,
) -> Task:
    """Is `call.reply` a real yes? `theirs` means that somebody said or typed it, so it isn't one of
    our scripted lines, which come with a meaning and a saved answer."""
    if theirs:
        call.reply_en = our_meaning(call.reply)
        call.reply_hi = our_meaning(call.reply, "hi")
    verdict = meaning = meaning_hi = None
    try:
        await limits.one_live_request()
        async with still_here(store, task_id, call.id):
            if theirs and not call.reply_en:
                meaning = asyncio.create_task(in_english(sarvam, limits, call.reply))
            if theirs and not call.reply_hi:
                meaning_hi = asyncio.create_task(in_hindi(sarvam, limits, call.reply))
            verdict = await judge_in_time(sarvam, call, now.date(), said_before)
            if meaning:
                call.reply_en = await meaning
                call.translated = bool(call.reply_en)
            if meaning_hi:
                call.reply_hi = await meaning_hi
                # Unchanged means they spoke Hindi, so nothing was translated.
                call.translated_hi = call.reply_hi not in (None, call.reply)
    except SarvamError:
        if theirs:
            raise
        verdict = saved_verdict(call.helper, call.planned_for, now.date())
    finally:
        for task in (meaning, meaning_hi):
            if task:
                task.cancel()
        if verdict is None:
            await give_reply_back(store, task_id, call.id)
    return await record_result(store, home, task_id, call, CallResult.CONNECTED, verdict, now)


def is_judging(call: Call, now: datetime) -> bool:
    return bool(call.replied_at and now - call.replied_at < QUIET_LIMIT)


@asynccontextmanager
async def still_here(store: Store, task_id: str, call_id: str) -> AsyncIterator[None]:
    async def say_so() -> None:
        while True:
            await asyncio.sleep(STILL_HERE_SECONDS)
            try:
                async with store.change(task_id) as task:
                    find_call(task, call_id).replied_at = now_ist()
            except Error as error:
                # Try again next time. If we went quiet now, the reply could be paid for twice.
                log.warning("Could not say still here: %s", type(error).__name__)

    saying = asyncio.create_task(say_so())
    try:
        yield
    finally:
        saying.cancel()
        # Wait until it has really stopped, so it can't write after the result is saved.
        await asyncio.gather(saying, return_exceptions=True)


async def judge_in_time(sarvam: Sarvam, call: Call, today: date, said_before: bool) -> Verdict:
    planned = call.planned_for
    try:
        async with asyncio.timeout(JUDGE_SECONDS):
            return await judge_reply(sarvam, call.question, call.reply, planned, today, said_before)
    except TimeoutError:
        raise SarvamError("Sarvam is taking too long right now. Please try again.") from None


async def in_english(sarvam: Sarvam, limits: Limits, reply: str) -> str | None:
    """For the user, who may not know the helper's language. Nice to have, so it never fails."""
    english = await translated(sarvam.in_english, limits, reply)
    return english if english and english.casefold() != reply.casefold() else None


async def in_hindi(sarvam: Sarvam, limits: Limits, reply: str) -> str | None:
    """The same for the Hindi screens. A reply that already is Hindi comes back unchanged."""
    return await translated(sarvam.in_hindi, limits, reply)


async def translated(
    translate: Callable[[str], Awaitable[str]], limits: Limits, reply: str
) -> str | None:
    try:
        async with asyncio.timeout(TRANSLATE_SECONDS):
            await limits.spend_on_voice(len(reply) * RUPEES_PER_CHARACTER)
            return await translate(reply) or None
    except (SarvamError, TimeoutError):
        return None
    except Exception as error:  # noqa: BLE001
        # Whatever it is, it must not cost them the verdict.
        log.warning("Could not translate a reply: %s", type(error).__name__)
        return None


async def give_reply_back(store: Store, task_id: str, call_id: str) -> None:
    """We couldn't judge it, so the user can answer again."""
    async with store.change(task_id) as task:
        call = find_call(task, call_id)
        if not call.ended_at:
            call.reply = call.reply_en = call.reply_hi = call.replied_at = None


async def record_result(
    store: Store,
    home: Home,
    task_id: str,
    call: Call,
    result: CallResult,
    verdict: Verdict | None,
    now: datetime,
) -> Task:
    """A call is over. Safe to run twice."""
    # In the demo everyone shares the same made-up helpers, so there it only counts for the task.
    if verdict and verdict.asked_not_to_call and not call.simulated:
        await store.stop_calling(call.helper)
    blocked = await store.not_to_call(home.id)
    # The user may have pressed stop in the meantime, so this reads the task again.
    async with store.change(task_id) as task:
        helpers = _helpers(task, home, blocked)
        finish_call(task, call.id, result, verdict, helpers, now)
        task.says = results_of(task, helpers, now.date())
        kept = find_call(task, call.id)
        if call.reply_en and not kept.reply_en:
            kept.reply_en, kept.translated = call.reply_en, call.translated
        if call.reply_hi and not kept.reply_hi:
            kept.reply_hi, kept.translated_hi = call.reply_hi, call.translated_hi
    return task


def _home(task: Task, home: Home) -> Home:
    """A simulated task stays with the made-up helpers, whatever this server does now."""
    return DEMO_HOME if task.simulated else home


def _helpers(task: Task, home: Home, blocked: set[str]) -> list[Helper]:
    # The user can change the language for one plan. A second call has to be in that one too.
    language = {"language": task.helper.language}
    helpers = [
        h.model_copy(update=language) if h.id == task.helper.id else h
        for h in _home(task, home).helpers
    ]
    if task.simulated:
        return helpers
    return [
        h.model_copy(update={"agreed_to_calls": h.agreed_to_calls and h.id not in blocked})
        for h in helpers
    ]
