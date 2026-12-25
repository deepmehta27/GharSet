"""The task endpoints: approve a plan, press a button, and play the helper in a simulated call."""

from datetime import date, datetime, time
from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field, field_validator

from app.config import Settings, get_settings
from app.demo import saved_verdict, scripted_reply
from app.household import DEMO_HELPERS, DEMO_OWNER
from app.phrases import opening_line
from app.sarvam import Sarvam, SarvamError, get_sarvam
from app.store import TaskStore, get_store
from app.task import Action, CallResult, Task, TaskError, act, find_call, finish_call, new_task
from app.verdict import judge_reply
from app.when import now_ist

router = APIRouter(prefix="/api/tasks")

StoreDep = Annotated[TaskStore, Depends(get_store)]
Now = Annotated[datetime, Depends(now_ist)]


class TaskRequest(BaseModel):
    """The plan after the user checked it. They may have changed any of it."""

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


@router.post("", status_code=201)
def create_task(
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
    details = body.model_dump(exclude={"helper_id"})
    return store.save(new_task(Task(simulated=True, helper=helper, **details), now))


@router.get("/{task_id}")
def read_task(task_id: str, store: StoreDep) -> Task:
    return store.get(task_id)


@router.post("/{task_id}/actions")
async def press_button(task_id: str, body: ActionRequest, store: StoreDep, now: Now) -> Task:
    task = store.get(task_id)
    call = act(task, body.action, body.version, DEMO_HELPERS, now)
    if call:
        helper, planned, today = call.helper, call.planned_for, now.date()
        call.question = opening_line(helper.language, helper.name, DEMO_OWNER, planned, today)
        call.question_en = opening_line("English", helper.name, DEMO_OWNER, planned, today)
    return store.save(task)


@router.post("/{task_id}/calls/{call_id}/simulate")
async def simulate_call(
    task_id: str,
    call_id: str,
    body: SimulatedCall,
    store: StoreDep,
    sarvam: Annotated[Sarvam, Depends(get_sarvam)],
    now: Now,
) -> Task:
    task = store.get(task_id)
    call = find_call(task, call_id)
    if not call.simulated:
        raise TaskError("This is a real call.")
    # Already finished, or another request is judging it right now. Don't pay twice.
    if call.ended_at or call.reply is not None:
        return task

    if body.result != CallResult.CONNECTED:
        finish_call(task, call_id, body.result, None, DEMO_HELPERS, now)
        return store.save(task)

    call.reply = body.reply
    if body.reply is None:
        call.reply, call.reply_en = scripted_reply(call.helper.id, call.planned_for)
    store.save(task)

    verdict = None
    try:
        verdict = await judge_reply(sarvam, call.question, call.reply, call.planned_for, now.date())
    except SarvamError:
        if body.reply is not None:
            raise
        verdict = saved_verdict(call.helper.id, call.planned_for, now.date())
    finally:
        # The user may have pressed stop while we were judging, so read the task again.
        task = store.get(task_id)
        if verdict:
            finish_call(task, call_id, CallResult.CONNECTED, verdict, DEMO_HELPERS, now)
        else:
            find_call(task, call_id).reply = None
        store.save(task)
    return task
