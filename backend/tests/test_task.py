from datetime import date, datetime, time, timedelta

import pytest

from app.household import DEMO_HELPERS
from app.task import CallResult, Task, TaskError, act, finish_call, new_task, offered_before
from app.verdict import Outcome, Verdict
from app.when import IST

NOW = datetime(2026, 12, 25, 18, 0, tzinfo=IST)
TOMORROW = date(2026, 12, 26)
SUNITA, REKHA, LAKSHMI, _ = DEMO_HELPERS


def verdict(outcome, **values):
    return Verdict(outcome=outcome, reason="", checks=[], probabilities={}, **values)


YES = verdict("confirmed", firm=True)
NO = verdict("declined")
VAGUE = verdict("unclear")
SEVEN_PM = verdict("counter_offer", firm=True, offered_day=TOMORROW, offered_time=time(19))


def make_task(helper=SUNITA, simulated=True, **values):
    details = {"day": TOMORROW, "arrive_at": time(18), "occasion": "dinner"} | values
    return new_task(Task(simulated=simulated, helper=helper, **details), NOW)


def press(task, action, now=NOW, helpers=DEMO_HELPERS):
    return act(task, action, task.version, helpers, now)


def end(task, answer=None, result="connected", helpers=DEMO_HELPERS):
    finish_call(task, task.calls[-1].id, CallResult(result), answer, helpers, NOW)


def buttons(task):
    return [option.action for option in task.options]


def test_the_main_story():
    task = make_task()
    assert (task.status, task.calls) == ("awaiting_approval", [])

    press(task, "call")
    assert task.headline == "Calling Sunita in Marathi."
    end(task, NO)
    assert task.status == "awaiting_backup_approval"
    assert task.headline == "Sunita can't come. Call Rekha, your backup?"
    assert len(task.calls) == 1  # Rekha is not called until the user says so.

    press(task, "call_backup")
    assert task.headline == "Calling Rekha in Hindi."
    end(task, YES)
    assert task.status == "confirmed"
    assert task.headline == "Dinner sorted. Rekha, 6 PM, confirmed."
    assert task.options == []


def test_a_repeated_result_never_causes_a_second_call():
    task = make_task()
    press(task, "call")
    end(task, NO)
    before = task.model_dump()
    end(task, NO)
    end(task, YES)  # Not even if the repeat says something else.
    assert task.model_dump() == before


def test_a_double_tap_places_one_call():
    task = make_task()
    seen = task.version
    act(task, "call", seen, DEMO_HELPERS, NOW)
    with pytest.raises(TaskError):
        act(task, "call", seen, DEMO_HELPERS, NOW)
    assert len(task.calls) == 1


def test_an_old_tap_on_call_backup_does_not_call_a_third_helper():
    third = REKHA.model_copy(update={"id": "h9", "name": "Meena", "backup_order": 3})
    helpers = [*DEMO_HELPERS, third]
    task = make_task()
    press(task, "call", helpers=helpers)
    end(task, NO, helpers=helpers)
    seen = task.version
    act(task, "call_backup", seen, helpers, NOW)
    end(task, NO, helpers=helpers)
    assert "call_backup" in buttons(task)
    with pytest.raises(TaskError):
        act(task, "call_backup", seen, helpers, NOW)
    assert len(task.calls) == 2


def test_no_one_left_to_call():
    task = make_task()
    press(task, "call")
    end(task, NO)
    press(task, "call_backup")
    end(task, NO)
    assert task.status == "failed"
    assert task.headline == "Rekha can't come. There is no one else to call."


def test_vague_answer_gets_one_more_call_and_then_the_backup():
    task = make_task()
    press(task, "call")
    end(task, VAGUE)
    assert (task.status, buttons(task)) == (
        "needs_decision",
        ["call_again", "call_backup", "stop"],
    )
    press(task, "call_again")
    end(task, VAGUE)
    assert (task.status, buttons(task)) == ("awaiting_backup_approval", ["call_backup", "stop"])
    assert [call.attempt for call in task.calls] == [1, 2]


NO_TIME = verdict("unclear", firm=True, can_accept=True)
BARE = verdict("unclear", firm=True, can_accept=True, shaky=True)


def test_a_clear_yes_without_a_time_is_up_to_the_user():
    task = make_task()
    press(task, "call")
    end(task, NO_TIME)
    assert (task.status, buttons(task)) == ("needs_decision", ["accept_yes", "call_again", "stop"])
    assert task.headline == "Sunita said yes, but didn't say the time."
    assert task.options[0].label == "OK, 6 PM"
    press(task, "call_again")
    end(task, NO_TIME)
    assert buttons(task) == ["accept_yes", "call_backup", "stop"]
    press(task, "accept_yes")
    assert task.headline == "Dinner sorted. Sunita, 6 PM, confirmed."
    assert len(task.calls) == 2


def test_a_bare_yes_is_never_the_first_thing_we_suggest():
    task = make_task()
    press(task, "call")
    end(task, BARE)
    assert buttons(task) == ["call_again", "accept_yes", "stop"]
    assert task.headline == "No clear answer from Sunita."
    press(task, "call_again")
    end(task, BARE)
    assert buttons(task) == ["call_backup", "accept_yes", "stop"]
    assert task.headline == "No clear answer from Sunita. Call Rekha, your backup?"


def test_only_a_yes_without_a_time_can_be_accepted():
    for answer in (VAGUE, NO):
        task = make_task()
        press(task, "call")
        end(task, answer)
        with pytest.raises(TaskError):
            press(task, "accept_yes")


def test_a_yes_can_not_be_accepted_after_its_time():
    task = make_task()
    press(task, "call")
    end(task, NO_TIME)
    with pytest.raises(TaskError, match="already passed"):
        press(task, "accept_yes", now=NOW + timedelta(days=3))
    assert task.status == "needs_decision"


def test_we_remember_the_time_they_offered():
    task = make_task()
    press(task, "call")
    assert not offered_before(task, task.calls[-1])
    end(task, SEVEN_PM.model_copy(update={"firm": False}))
    press(task, "accept_offer")
    assert offered_before(task, task.calls[-1])


def test_what_we_asked_for_is_not_their_offer():
    task = make_task()
    press(task, "call")
    end(task, VAGUE)
    press(task, "call_again")
    assert not offered_before(task, task.calls[-1])
    # A day without a time is not enough either.
    task = make_task()
    press(task, "call")
    end(task, verdict("counter_offer", firm=True, offered_day=date(2026, 12, 27)))
    press(task, "accept_offer")
    assert not offered_before(task, task.calls[-1])


@pytest.mark.parametrize("result", ["no_answer", "busy", "failed"])
def test_not_reached(result):
    task = make_task()
    press(task, "call")
    end(task, result=result)
    assert task.status == "awaiting_backup_approval"
    assert buttons(task) == ["call_again", "call_backup", "stop"]


def test_not_reached_twice_and_no_backup():
    task = make_task(helper=LAKSHMI)
    press(task, "call")
    end(task, result="no_answer")
    assert (task.status, buttons(task)) == ("needs_decision", ["call_again", "stop"])
    press(task, "call_again")
    end(task, result="no_answer")
    assert task.status == "failed"


def test_accepting_another_time_needs_no_second_call_if_it_was_a_sure_yes():
    task = make_task()
    press(task, "call")
    end(task, SEVEN_PM)
    assert task.headline == "Sunita can come at 7 PM."
    press(task, "accept_offer")
    assert task.headline == "Dinner sorted. Sunita, 7 PM, confirmed."
    assert len(task.calls) == 1


def test_accepting_a_day_without_a_time_means_calling_again():
    task = make_task()
    press(task, "call")
    end(task, verdict("counter_offer", firm=True, offered_day=date(2026, 12, 27)))
    assert task.options[0].label == "Call Sunita again to fix Sunday, 6 PM"
    press(task, "accept_offer")
    assert task.status == "calling"
    assert task.calls[-1].planned_for == datetime(2026, 12, 27, 18)


def test_an_unsure_yes_to_another_time_is_not_confirmed_by_accepting_it():
    task = make_task()
    press(task, "call")
    end(task, SEVEN_PM.model_copy(update={"firm": False}))
    press(task, "accept_offer")
    assert task.status == "calling"


def test_someone_who_asks_us_to_stop_is_never_called_again():
    task = make_task()
    press(task, "call")
    end(task, verdict("unclear", asked_not_to_call=True))
    assert buttons(task) == ["call_backup", "stop"]
    assert "asked me not to call again" in task.headline


def test_stop_during_a_call():
    task = make_task()
    press(task, "call")
    press(task, "stop")
    end(task, NO)
    assert (task.status, task.options) == ("cancelled", [])


def test_stop_during_a_call_but_the_helper_had_said_yes():
    task = make_task()
    press(task, "call")
    press(task, "stop")
    end(task, YES)
    assert task.status == "cancelled"
    assert task.headline == "Stopped, but Sunita said yes. Please tell them."


def test_no_consent_means_no_call():
    with pytest.raises(TaskError):
        make_task(helper=SUNITA.model_copy(update={"agreed_to_calls": False}))


def test_a_backup_without_consent_is_skipped():
    helpers = [SUNITA, REKHA.model_copy(update={"agreed_to_calls": False})]
    task = make_task()
    press(task, "call")
    end(task, NO, helpers=helpers)
    assert task.status == "failed"


@pytest.mark.parametrize(
    ("clock", "allowed"),
    [("07:59", False), ("08:00", True), ("21:59", True), ("22:00", False), ("02:00", False)],
)
def test_real_calls_only_ring_between_8_and_10(clock, allowed):
    now = datetime.combine(NOW.date(), time.fromisoformat(clock), tzinfo=IST)
    task = make_task(simulated=False)
    if allowed:
        assert press(task, "call", now=now)
    else:
        with pytest.raises(TaskError, match="between 8 AM and 10 PM"):
            press(task, "call", now=now)


def test_simulated_calls_work_at_night():
    assert press(make_task(), "call", now=NOW.replace(hour=23))


@pytest.mark.parametrize("day", [date(2026, 12, 25), date(2027, 1, 2)])
def test_time_already_passed_or_too_far_ahead(day):
    with pytest.raises(TaskError):
        make_task(day=day, arrive_at=time(17))


def test_every_outcome_leads_somewhere():
    for outcome in Outcome:
        task = make_task()
        press(task, "call")
        end(task, verdict(outcome, offered_day=TOMORROW, offered_time=time(19)))
        assert task.status != "calling"
        assert task.headline
        assert task.options or task.status in ("confirmed", "failed")
