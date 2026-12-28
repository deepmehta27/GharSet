"""Step 3: the call flow. One task goes from "approved" to "sorted" or "no one left".

Plain rules only. There is no model, network or phone in this file, so every path can be tested.

    awaiting_approval -> calling -> confirmed
                                 -> awaiting_backup_approval -> calling (next helper)
                                 -> needs_decision           -> calling (same helper) or confirmed
                                 -> failed

The user can stop at any point. Every single call needs their approval.
"""

from datetime import date, datetime, time, timedelta
from enum import StrEnum
from uuid import uuid4

from pydantic import BaseModel, Field, computed_field

from app.household import Helper
from app.verdict import Outcome, Verdict
from app.when import IST, say_time

MAX_ATTEMPTS = 2
CALLS_FROM = time(8)
CALLS_UNTIL = time(22)
DAYS_AHEAD = 7


class TaskError(Exception):
    """This step is not allowed. The message is safe to show on screen."""


class Status(StrEnum):
    AWAITING_APPROVAL = "awaiting_approval"
    CALLING = "calling"
    AWAITING_BACKUP_APPROVAL = "awaiting_backup_approval"
    NEEDS_DECISION = "needs_decision"
    CONFIRMED = "confirmed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class Action(StrEnum):
    CALL = "call"
    CALL_AGAIN = "call_again"
    CALL_BACKUP = "call_backup"
    ACCEPT_OFFER = "accept_offer"
    # A yes, but the helper didn't say the time or may be late. Good enough only if the user says so.
    ACCEPT_YES = "accept_yes"
    STOP = "stop"


class CallResult(StrEnum):
    CONNECTED = "connected"
    NO_ANSWER = "no_answer"
    BUSY = "busy"
    FAILED = "failed"
    # Only for a real call. It may have rung, but we never heard how it went.
    UNKNOWN = "unknown"


NOT_REACHED = {
    CallResult.NO_ANSWER: "{name} didn't pick up.",
    CallResult.BUSY: "{name}'s phone was busy.",
    CallResult.FAILED: "The call to {name} didn't go through.",
    CallResult.UNKNOWN: "I don't know how the call to {name} went. Please ask them.",
}


class Option(BaseModel):
    """One button the user can press now."""

    action: Action
    label: str


class Call(BaseModel):
    id: str = Field(default_factory=lambda: uuid4().hex)
    helper: Helper
    attempt: int
    simulated: bool
    planned_for: datetime
    started_at: datetime
    ended_at: datetime | None = None
    # Sarvam's name for a real call, to ask how it went.
    attempt_id: str | None = None
    question: str = ""
    question_en: str = ""
    reply: str | None = None
    replied_at: datetime | None = None
    # How often we asked the models about the reply in a real call. That has to end at some point.
    tries: int = 0
    reply_en: str | None = None
    # True if Sarvam translated `reply_en`. The scripted lines have a meaning written by us.
    translated: bool = False
    # The same in Hindi, for the Hindi screens.
    reply_hi: str | None = None
    translated_hi: bool = False
    # The verdict didn't wait for the translation. The app asks for it next.
    meaning_due: bool = False
    result: CallResult | None = None
    verdict: Verdict | None = None


class Task(BaseModel):
    id: str = Field(default_factory=lambda: uuid4().hex)
    # Goes up on every change. A button press must name the version the user was looking at,
    # so a double tap can never place two calls.
    version: int = 1
    simulated: bool
    helper: Helper
    day: date
    arrive_at: time
    occasion: str | None = None
    people: int | None = None
    message: str = ""
    status: Status = Status.AWAITING_APPROVAL
    headline: str = ""
    options: list[Option] = []
    calls: list[Call] = []
    # The headline for a call that is over, in every language the user may speak.
    says: dict[str, str] = {}

    @computed_field
    @property
    def planned_for(self) -> datetime:
        """Indian time, without a timezone, like every time in this app."""
        return datetime.combine(self.day, self.arrive_at)

    @computed_field
    @property
    def can_say_yes(self) -> bool:
        """We asked "Is that OK?" or "Should I call Rekha?", so the user may also answer by voice."""
        first = self.options[0].action if self.options else None
        if first == Action.ACCEPT_OFFER:
            return self.calls[-1].verdict.settled or self.yes_calls
        return first == Action.ACCEPT_YES or self.yes_calls

    @computed_field
    @property
    def yes_calls(self) -> bool:
        """A yes to our question calls someone, and doesn't book them. That may only be said in a
        simulation. A TV can say yes too, so a phone that really rings always needs a tap. And so
        does the first call, because nobody asked about it out loud."""
        if not self.simulated or not self.calls or not self.options:
            return False
        first = self.options[0].action
        if first == Action.ACCEPT_OFFER:
            return not self.calls[-1].verdict.settled
        return first in (Action.CALL_AGAIN, Action.CALL_BACKUP)

    def _move(self, status: Status, headline: str, options: list[Option] | None = None) -> None:
        self.status, self.headline, self.options = status, headline, options or []
        self.version += 1


def new_task(task: Task, now: datetime) -> Task:
    """Check the approved plan and put the first question to the user."""
    _check_time(task.planned_for, now)
    if task.day > now.date() + timedelta(days=DAYS_AHEAD):
        raise TaskError(f"I can plan up to {DAYS_AHEAD} days ahead.")
    _check_consent(task, task.helper)
    task.status = Status.AWAITING_APPROVAL
    task.headline = f"Call {task.helper.name} in {task.helper.language}?"
    task.options = [
        Option(action=Action.CALL, label=f"Call {task.helper.name}"),
        Option(action=Action.STOP, label="Not now"),
    ]
    return task


def act(
    task: Task, action: Action, version: int, helpers: list[Helper], now: datetime
) -> Call | None:
    """The user pressed a button. Returns the new call if one has to be placed."""
    if version != task.version:
        raise TaskError("Something changed since you looked. Please check again.")
    if action not in [option.action for option in task.options]:
        raise TaskError("That is not possible right now.")

    if action == Action.STOP:
        headline = "Stopped. No one is booked."
        # Once we have their words, they have hung up.
        if task.status == Status.CALLING and not task.simulated and not task.calls[-1].reply:
            name = task.helper.name
            headline = f"Stopped, but I can't hang up a real call. Please tell {name} yourself."
        task._move(Status.CANCELLED, headline)
        return None
    if action == Action.ACCEPT_OFFER:
        verdict = task.calls[-1].verdict
        task.day = verdict.offered_day
        task.arrive_at = verdict.offered_time or task.arrive_at
        if verdict.settled:
            _confirm(task)
            return None
    if action == Action.ACCEPT_YES:
        _check_time(task.planned_for, now)
        _confirm(task)
        return None
    if action == Action.CALL_BACKUP:
        helper = next_backup(task, helpers)
    else:
        # Look them up again. They may have asked for no more calls since the task was made.
        helper = next((h for h in helpers if h.id == task.helper.id), None)
    if helper is None:
        raise TaskError("That helper is not in your list.")
    return _place_call(task, helper, now)


def finish_call(
    task: Task,
    call_id: str,
    result: CallResult,
    verdict: Verdict | None,
    helpers: list[Helper],
    now: datetime,
) -> None:
    """A call ended. Safe to run twice: a repeated result changes nothing."""
    call = find_call(task, call_id)
    if call.ended_at:
        return
    call.ended_at, call.result, call.verdict = now, result, verdict
    if task.status == Status.CALLING:
        _next_step(task, call, helpers, now)
    elif verdict and verdict.outcome == Outcome.CONFIRMED:
        # Stopped during the call, but the helper had already agreed.
        task._move(Status.CANCELLED, f"Stopped, but {call.helper.name} said yes. Please tell them.")


def find_call(task: Task, call_id: str) -> Call:
    call = next((c for c in task.calls if c.id == call_id), None)
    if call is None:
        raise TaskError("There is no such call.")
    return call


def offered_before(task: Task, call: Call) -> bool:
    """This call is about the day and time that the helper offered in the call before it."""
    earlier = [c for c in task.calls if c.helper.id == call.helper.id and c.attempt < call.attempt]
    verdict = earlier[-1].verdict if earlier else None
    if not verdict or verdict.outcome != Outcome.COUNTER_OFFER or not verdict.offered_time:
        return False
    return datetime.combine(verdict.offered_day, verdict.offered_time) == call.planned_for


def next_backup(task: Task, helpers: list[Helper]) -> Helper | None:
    """The next helper with the same job who agreed to calls and wasn't tried yet."""
    tried = {call.helper.id for call in task.calls}
    left = [
        h
        for h in helpers
        if h.household_id == task.helper.household_id
        and h.role == task.helper.role
        and h.agreed_to_calls
        and h.id not in tried
    ]
    return min(left, key=lambda h: h.backup_order, default=None)


def time_in_question(task: Task) -> time:
    """The time that "Is that OK?" is about."""
    offered = task.options[0].action == Action.ACCEPT_OFFER
    return (offered and task.calls[-1].verdict.offered_time) or task.arrive_at


def _next_step(task: Task, call: Call, helpers: list[Helper], now: datetime) -> None:
    name = call.helper.name
    verdict = call.verdict
    outcome = verdict.outcome if verdict else None
    if outcome == Outcome.CONFIRMED:
        return _confirm(task)

    backup = next_backup(task, helpers)
    can_retry = _attempts(task, call.helper) < MAX_ATTEMPTS and not said_stop(task, call.helper)
    options = []
    status = Status.NEEDS_DECISION
    # A yes, only not to the exact time. We ask the user, but don't suggest it first if it was shaky.
    accept = []
    if verdict and verdict.can_accept and task.planned_for > now.replace(tzinfo=None):
        label = f"OK, {say_time(task.arrive_at)}"
        accept = [Option(action=Action.ACCEPT_YES, label=label)]

    if outcome == Outcome.COUNTER_OFFER:
        offer = datetime.combine(verdict.offered_day, verdict.offered_time or task.arrive_at)
        said = _say_offer(offer, task.planned_for)
        headline = f"{name} can come {said}."
        if offer > now.replace(tzinfo=None):
            if verdict.settled:
                options.append(Option(action=Action.ACCEPT_OFFER, label=f"OK, {said}"))
            elif can_retry:
                label = f"Call {name} again to fix {offer:%A}, {say_time(offer.time())}"
                options.append(Option(action=Action.ACCEPT_OFFER, label=label))
    elif outcome == Outcome.UNCLEAR:
        headline = f"No clear answer from {name}."
        if verdict.unchecked:
            headline = f"I couldn't check what {name} said. Please read it yourself."
        if accept and not verdict.shaky:
            headline = f"{name} said yes, but didn't say the time."
            options += accept
        if can_retry:
            options.append(Option(action=Action.CALL_AGAIN, label=f"Call {name} once more"))
    elif outcome == Outcome.DECLINED:
        headline = f"{name} can't come."
        status = Status.AWAITING_BACKUP_APPROVAL
    else:
        headline = NOT_REACHED[call.result].format(name=name)
        status = Status.AWAITING_BACKUP_APPROVAL
        if can_retry:
            options.append(Option(action=Action.CALL_AGAIN, label=f"Try {name} again"))

    if said_stop(task, call.helper):
        headline += " They asked me not to call again, so I won't."
    if backup and not (accept and can_retry):
        options.append(Option(action=Action.CALL_BACKUP, label=f"Call {backup.name}"))
    if accept and verdict.shaky:
        options += accept
    if not options:
        return task._move(Status.FAILED, f"{headline} There is no one else to call.")

    if options[0].action == Action.CALL_BACKUP:
        status = Status.AWAITING_BACKUP_APPROVAL
        headline += f" Call {backup.name}, your backup?"
    elif not backup:
        status = Status.NEEDS_DECISION
    options.append(Option(action=Action.STOP, label="Stop here"))
    task._move(status, headline, options)


def _place_call(task: Task, helper: Helper, now: datetime) -> Call:
    """The last gate before a phone rings. Every rule about calling people is checked here,
    except how many calls a day are enough. That needs the counters, see tasks_api.py."""
    _check_consent(task, helper)
    _check_time(task.planned_for, now)
    if _attempts(task, helper) >= MAX_ATTEMPTS:
        raise TaskError(f"I already called {helper.name} {MAX_ATTEMPTS} times.")
    # A simulated call rings no one, so judges can try the demo at night.
    if not task.simulated and not CALLS_FROM <= now.time() < CALLS_UNTIL:
        raise TaskError("I only call people between 8 AM and 10 PM.")

    call = Call(
        helper=helper,
        attempt=_attempts(task, helper) + 1,
        simulated=task.simulated,
        planned_for=task.planned_for,
        started_at=now,
    )
    task.calls.append(call)
    task.helper = helper
    task._move(
        Status.CALLING,
        f"Calling {helper.name} in {helper.language}.",
        [Option(action=Action.STOP, label="Stop the call")],
    )
    return call


def _confirm(task: Task) -> None:
    what = f"{task.occasion[0].upper()}{task.occasion[1:]} sorted." if task.occasion else "Sorted."
    task._move(
        Status.CONFIRMED, f"{what} {task.helper.name}, {say_time(task.arrive_at)}, confirmed."
    )


def _say_offer(offer: datetime, planned: datetime) -> str:
    clock = say_time(offer.time())
    if offer.date() == planned.date():
        return f"at {clock}"
    return f"on {offer:%A}" if offer.time() == planned.time() else f"on {offer:%A} at {clock}"


def _attempts(task: Task, helper: Helper) -> int:
    return sum(call.helper.id == helper.id for call in task.calls)


def said_stop(task: Task, helper: Helper) -> bool:
    return any(
        call.verdict and call.verdict.asked_not_to_call
        for call in task.calls
        if call.helper.id == helper.id
    )


def _check_consent(task: Task, helper: Helper) -> None:
    if not helper.agreed_to_calls or said_stop(task, helper):
        raise TaskError(f"{helper.name} has not agreed to these calls.")


def _check_time(planned: datetime, now: datetime) -> None:
    if planned.replace(tzinfo=IST) <= now:
        raise TaskError("That time has already passed.")
