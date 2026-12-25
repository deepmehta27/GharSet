import json
from datetime import date, datetime, time

import pytest

from app.household import DEMO_HELPERS
from app.plan import build_plan, make_plan
from app.when import IST

NOW = datetime(2026, 12, 25, 17, 0, tzinfo=IST)
TEXT = "Kal 4 log dinner pe hain, Sunita ko bol do 6 baje aaye"
DINNER = {
    "helper_name": "Sunita",
    "role": "cook",
    "day_words": "Kal",
    "day": "kal",
    "time_words": "6 baje",
    "hour": 6,
    "minute": None,
    "period": "evening",
    "period_basis": "from_context",
    "occasion": "dinner for guests",
    "people": 4,
    "message": "Dinner is for 4 people.",
}


def plan_for(text=TEXT, **changes):
    return build_plan(DINNER | changes, text, DEMO_HELPERS, NOW)


def test_the_main_story():
    plan = plan_for()
    assert (plan.helper.name, plan.helper.language) == ("Sunita", "Marathi")
    assert (plan.day, plan.arrive_at, plan.people) == (date(2026, 12, 26), time(18), 4)
    assert plan.ready
    assert plan.assumptions == ["I took the time as 6 PM."]


NO_NAME = "Kal cook ko 6 baje bulao"


@pytest.mark.parametrize(
    ("text", "changes", "question"),
    [
        (TEXT, {"time_words": None, "hour": None}, "What time should they come?"),
        (TEXT, {"period": "not_stated"}, "Is 6 in the morning or the evening?"),
        (TEXT, {"day": "not_stated"}, "Which day should they come?"),
        (NO_NAME, {"helper_name": None, "role": "not_stated"}, "Who should I call?"),
        (
            "Kal Meena ko 6 baje bulao",
            {"helper_name": "Meena"},
            "Meena is not in your helper list. Who should I call?",
        ),
        (
            "Aaj Sunita ko 4 baje bulao",
            {"day_words": "Aaj", "day": "aaj", "time_words": "4 baje", "hour": 4},
            "That time has already passed. When should they come?",
        ),
    ],
)
def test_it_asks_instead_of_guessing(text, changes, question):
    plan = plan_for(text, **changes)
    assert plan.questions == [question]
    assert not plan.ready


def test_without_a_name_it_picks_the_first_helper_and_says_so():
    plan = plan_for(NO_NAME, helper_name=None)
    assert plan.helper.name == "Sunita"
    assert "I picked Sunita" in plan.assumptions[0]


def test_a_name_in_the_text_counts_even_if_the_model_missed_it():
    assert plan_for(helper_name=None).assumptions == ["I took the time as 6 PM."]


def test_a_made_up_day_or_time_is_asked_about():
    plan = plan_for("Sunita ko dinner ke liye bulao")
    assert plan.questions == ["Which day should they come?", "What time should they come?"]


@pytest.mark.parametrize(
    "message", ["Please come at 6 PM.", "6 baje aana hai", "Dinner is at 18:30.", None]
)
def test_the_message_never_carries_a_clock_time(message):
    """The user can still change the time, and the helper must only hear the approved one."""
    assert plan_for(message=message).message == ""


async def test_make_plan_sends_the_request_once(fake_sarvam):
    sarvam, client = fake_sarvam(chat=json.dumps(DINNER))
    plan = await make_plan(sarvam, TEXT, DEMO_HELPERS, NOW)
    assert plan.ready
    assert len(client.chat_requests) == 1
    assert client.chat_requests[0]["model"] == "sarvam-105b"
    assert sarvam.rupees == pytest.approx(0.0125)


@pytest.mark.parametrize(
    ("occasion", "people", "expected"),
    [
        ("dinner for four", 4, "dinner"),
        ("dinner for 10 guests", 10, "dinner"),
        ("flowers for puja", 4, "flowers for puja"),
        ("dinner for four", None, "dinner for four"),
        (None, 4, None),
    ],
)
def test_the_number_of_people_is_not_said_twice(occasion, people, expected):
    assert plan_for(occasion=occasion, people=people).occasion == expected
