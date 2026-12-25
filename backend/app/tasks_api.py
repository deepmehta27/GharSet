"""The task endpoints: approve a plan, press a button, and play the helper in a simulated call."""

from datetime import date, datetime, time, timedelta
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field, field_validator

from app.config import Settings, get_settings
from app.demo import saved_verdict, scripted_reply
from app.household import DEMO_HELPERS, DEMO_HOUSEHOLD, DEMO_OWNER, Helper
from app.limits import Limits, get_limits, get_store, limit_changes
from app.phrases import opening_line
from app.sarvam import Sarvam, SarvamError, get_sarvam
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
)
from app.verdict import Verdict, judge_reply
from app.when import now_ist

router = APIRouter(prefix="/api/tasks")

StoreDep = Annotated[Store, Depends(get_store)]
Now = Annotated[datetime, Depends(now_ist)]

# Judging never takes this long. If it did, the server stopped halfway and we can try again.
JUDGING_LIMIT = timedelta(minutes=3)


class TaskRequest(BaseModel):
    """The plan after the user checked it. They may have changed any of it."""

    # The app picks this. If it never hears back and sends the plan again, it gets the same task,
    # so the helper is never called twice for one approval.
    id: UUID = Field(default_factory=uuid4)
    helper_id: str
    day: date
    # Indian time, for example 18:00
    arrive_at: time
    occasion: str | None = Field(default=None, max_length=60)
    people: int | None = Field(default=None, ge=1, le=500)
    message: str = Field(default="", max_length=300)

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
    reply: str | None = Field(default=None, min_length=1, max_length=400)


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
    details = body.model_dump(exclude={"id", "helper_id"})
    task = Task(id=body.id.hex, simulated=True, helper=helper, **details)
    return await store.add(new_task(task, now))


@router.get("/{task_id}")
async def read_task(task_id: str, store: StoreDep) -> Task:
    return await store.get(task_id)


@router.post("/{task_id}/actions", dependencies=[Depends(limit_changes)])
async def press_button(task_id: str, body: ActionRequest, store: StoreDep, now: Now) -> Task:
    blocked = await store.not_to_call(DEMO_HOUSEHOLD)
    async with store.change(task_id) as task:
        call = act(task, body.action, body.version, _helpers(task, blocked), now)
        if call:
            helper, planned, today = call.helper, call.planned_for, now.date()
            call.question = opening_line(helper.language, helper.name, DEMO_OWNER, planned, today)
            call.question_en = opening_line("English", helper.name, DEMO_OWNER, planned, today)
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
        # Already finished, or another request is judging it right now. Don't pay twice.
        judging = call.replied_at and now - call.replied_at < JUDGING_LIMIT
        if call.ended_at or judging:
            return task
        if body.result == CallResult.CONNECTED:
            call.reply, call.reply_en, call.replied_at = body.reply, None, now
            if body.reply is None:
                call.reply, call.reply_en = scripted_reply(call.helper.id, call.planned_for)

    if body.result != CallResult.CONNECTED:
        return await record_result(store, task_id, call, body.result, None, now)

    verdict = None
    try:
        await limits.one_live_request()
        verdict = await judge_reply(sarvam, call.question, call.reply, call.planned_for, now.date())
    except SarvamError:
        if body.reply is not None:
            raise
        verdict = saved_verdict(call.helper.id, call.planned_for, now.date())
    finally:
        if verdict is None:
            await give_reply_back(store, task_id, call_id)
    return await record_result(store, task_id, call, CallResult.CONNECTED, verdict, now)


async def give_reply_back(store: Store, task_id: str, call_id: str) -> None:
    """We couldn't judge it, so the user can answer again."""
    async with store.change(task_id) as task:
        call = find_call(task, call_id)
        if not call.ended_at:
            call.reply = call.reply_en = call.replied_at = None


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
        finish_call(task, call.id, result, verdict, _helpers(task, blocked), now)
    return task


def _helpers(task: Task, blocked: set[str]) -> list[Helper]:
    if task.simulated:
        return DEMO_HELPERS
    return [
        h.model_copy(update={"agreed_to_calls": h.agreed_to_calls and h.id not in blocked})
        for h in DEMO_HELPERS
    ]
