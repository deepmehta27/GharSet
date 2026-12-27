"""The task endpoints: approve a plan, press a button, and play the helper in a simulated call."""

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

from app.config import Settings, get_settings
from app.demo import saved_verdict, scripted_meaning_hi, scripted_reply
from app.household import DEMO_HELPERS, DEMO_HOUSEHOLD, DEMO_OWNER, Helper, Language
from app.limits import Limits, get_limits, get_store, limit_changes
from app.meanings import our_meaning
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
from app.verdict import Verdict, judge_reply
from app.when import now_ist

log = logging.getLogger("gharset.tasks")
router = APIRouter(prefix="/api/tasks")

StoreDep = Annotated[Store, Depends(get_store)]
Now = Annotated[datetime, Depends(now_ist)]

# Normally a few seconds. After this we give up, so the user is never left waiting.
JUDGE_SECONDS = 60
# While judging, the server says "still here" this often. If it goes quiet for longer than
# QUIET_LIMIT it has stopped halfway, and the reply can be sent again.
STILL_HERE_SECONDS = 5
# The verdict doesn't wait longer than this for the English version.
TRANSLATE_SECONDS = 3
QUIET_LIMIT = timedelta(seconds=20)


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
async def create_task(
    body: TaskRequest,
    store: StoreDep,
    settings: Annotated[Settings, Depends(get_settings)],
    now: Now,
) -> Task:
    if not settings.demo_mode:
        raise TaskError("Real calls are not connected yet. Only demo mode works.")
    helper = next((h for h in DEMO_HELPERS if h.id == body.helper_id), None)
    if helper is None:
        raise TaskError("That helper is not in your list.")
    if body.language:
        helper = helper.model_copy(update={"language": body.language})
    details = body.model_dump(exclude={"id", "helper_id", "language"})
    task = Task(id=body.id.hex, simulated=True, helper=helper, **details)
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
async def press_button(task_id: str, body: ActionRequest, store: StoreDep, now: Now) -> Task:
    blocked = await store.not_to_call(DEMO_HOUSEHOLD)
    async with store.change(task_id) as task:
        helpers = _helpers(task, blocked)
        call = act(task, body.action, body.version, helpers, now)
        task.says = results_of(task, helpers, now.date())
        if call:
            helper, planned, today = call.helper, call.planned_for, now.date()
            # Only if they heard us before. A call nobody picked up starts from the beginning.
            again = any(
                other.helper.id == helper.id and other.result == CallResult.CONNECTED
                for other in task.calls
                if other is not call
            )
            for language, field in [(helper.language, "question"), ("English", "question_en")]:
                line = opening_line(language, helper.name, DEMO_OWNER, planned, today, again)
                setattr(call, field, line)
    return task


@router.post("/{task_id}/calls/{call_id}/simulate", dependencies=[Depends(limit_changes)])
async def simulate_call(
    task_id: str,
    call_id: str,
    body: SimulatedCall,
    store: StoreDep,
    sarvam: Annotated[Sarvam, Depends(get_sarvam)],
    limits: Annotated[Limits, Depends(get_limits)],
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
        return await record_result(store, task_id, call, body.result, None, now)

    if body.reply:
        call.reply_en = our_meaning(body.reply)
        call.reply_hi = our_meaning(body.reply, "hi")
    verdict = meaning = meaning_hi = None
    try:
        await limits.one_live_request()
        async with still_here(store, task_id, call_id):
            if body.reply and not call.reply_en:
                meaning = asyncio.create_task(in_english(sarvam, limits, body.reply))
            if body.reply and not call.reply_hi:
                meaning_hi = asyncio.create_task(in_hindi(sarvam, limits, body.reply))
            verdict = await judge_in_time(sarvam, call, now.date(), said_before)
            if meaning:
                call.reply_en = await meaning
                call.translated = bool(call.reply_en)
            if meaning_hi:
                call.reply_hi = await meaning_hi
                # Unchanged means they spoke Hindi, so nothing was translated.
                call.translated_hi = call.reply_hi not in (None, body.reply)
    except SarvamError:
        if body.reply is not None:
            raise
        verdict = saved_verdict(call.helper, call.planned_for, now.date())
    finally:
        for task in (meaning, meaning_hi):
            if task:
                task.cancel()
        if verdict is None:
            await give_reply_back(store, task_id, call_id)
    return await record_result(store, task_id, call, CallResult.CONNECTED, verdict, now)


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
    blocked = await store.not_to_call(DEMO_HOUSEHOLD)
    # The user may have pressed stop in the meantime, so this reads the task again.
    async with store.change(task_id) as task:
        helpers = _helpers(task, blocked)
        finish_call(task, call.id, result, verdict, helpers, now)
        task.says = results_of(task, helpers, now.date())
        kept = find_call(task, call.id)
        if call.reply_en and not kept.reply_en:
            kept.reply_en, kept.translated = call.reply_en, call.translated
        if call.reply_hi and not kept.reply_hi:
            kept.reply_hi, kept.translated_hi = call.reply_hi, call.translated_hi
    return task


def _helpers(task: Task, blocked: set[str]) -> list[Helper]:
    # The user can change the language for one plan. A second call has to be in that one too.
    language = {"language": task.helper.language}
    helpers = [h.model_copy(update=language) if h.id == task.helper.id else h for h in DEMO_HELPERS]
    if task.simulated:
        return helpers
    return [
        h.model_copy(update={"agreed_to_calls": h.agreed_to_calls and h.id not in blocked})
        for h in helpers
    ]
