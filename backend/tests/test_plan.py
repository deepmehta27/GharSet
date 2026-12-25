import json
from datetime import date, datetime, time

import pytest

from app.household import DEMO_HELPERS
from app.plan import build_plan, make_plan
from app.when import IST

NOW = datetime(2026, 12, 25, 17, 0, tzinfo=IST)
DINNER = {
    "helper_name": "Sunita",
    "role": "cook",
    "day": "kal",
    "hour": 6,
    "minute": None,
    "period": "evening",
    "period_basis": "from_context",
    "occasion": "dinner for guests",
    "people": 4,
    "message": "Please come at 6, there are 4 people for dinner.",
}


def plan_for(**changes):
    return build_plan(DINNER | changes, DEMO_HELPERS, NOW)


def test_the_main_story():
    plan = plan_for()
    assert (plan.helper.name, plan.helper.language) == ("Sunita", "Marathi")
    assert (plan.day, plan.arrive_at, plan.people) == (date(2026, 12, 26), time(18), 4)
    assert plan.ready
    assert plan.assumptions == ["I took the time as 6 PM."]


@pytest.mark.parametrize(
    ("changes", "question"),
    [
        ({"hour": None}, "What time should they come?"),
        ({"period": "not_stated"}, "Is 6 in the morning or the evening?"),
        ({"day": "not_stated"}, "Which day should they come?"),
        ({"helper_name": None, "role": "not_stated"}, "Who should I call?"),
        ({"helper_name": "Asha"}, "Asha is not in your helper list. Who should I call?"),
        ({"day": "aaj", "hour": 4}, "That time has already passed. When should they come?"),
    ],
)
def test_it_asks_instead_of_guessing(changes, question):
    plan = plan_for(**changes)
    assert plan.questions == [question]
    assert not plan.ready


def test_without_a_name_it_picks_the_first_helper_and_says_so():
    plan = plan_for(helper_name=None)
    assert plan.helper.name == "Sunita"
    assert "I picked Sunita" in plan.assumptions[0]


async def test_make_plan_sends_the_request_once(fake_sarvam):
    sarvam, client = fake_sarvam(chat=json.dumps(DINNER))
    plan = await make_plan(sarvam, "Sunita ko bol do", DEMO_HELPERS, NOW)
    assert plan.ready
    assert len(client.chat_requests) == 1
    assert client.chat_requests[0]["model"] == "sarvam-105b"
    assert sarvam.rupees == pytest.approx(0.0125)
