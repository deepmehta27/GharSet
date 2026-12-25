import json
from datetime import date, datetime, time

import pytest

from app.verdict import decide, judge_reply

TODAY = date(2026, 12, 25)
SIX_PM = datetime(2026, 12, 26, 18)
YES = {"confirmed": 0.95, "declined": 0.02, "unclear": 0.03}
NO = {"confirmed": 0.05, "declined": 0.90, "unclear": 0.05}
VAGUE = {"confirmed": 0.20, "declined": 0.10, "unclear": 0.70}
FAIRLY_SURE = {"confirmed": 0.77, "declined": 0.21, "unclear": 0.02}


def heard(hour=6, period="not_stated", day="not_stated"):
    return {"hour": hour, "minute": None, "period": period, "day": day}


@pytest.mark.parametrize(
    ("probabilities", "contradiction", "time_heard", "outcome"),
    [
        (YES, 0.1, heard(), "confirmed"),
        (NO, 0.1, None, "declined"),
        (VAGUE, 0.1, None, "unclear"),
        # Each check on its own must be able to stop a "confirmed".
        ({"confirmed": 0.84, "declined": 0.06, "unclear": 0.10}, 0.1, heard(), "unclear"),
        (YES, 0.7, heard(), "unclear"),
        (YES, 0.1, heard(hour=None), "unclear"),
        (YES, 0.1, None, "unclear"),
        (YES, 0.1, heard(hour=7), "counter_offer"),
        (YES, 0.1, heard(period="morning"), "counter_offer"),
        (YES, 0.1, heard(day="kal"), "confirmed"),
        (YES, 0.1, heard(day="parso"), "counter_offer"),
        (YES, 0.1, heard(hour=None, day="parso"), "counter_offer"),
        # A fairly sure yes to another day or time is passed on. It never becomes "confirmed".
        (FAIRLY_SURE, 0.1, heard(day="parso"), "counter_offer"),
        (FAIRLY_SURE, 0.1, heard(hour=7), "counter_offer"),
        (FAIRLY_SURE, 0.1, heard(), "unclear"),
        (FAIRLY_SURE, 0.1, heard(hour=None), "unclear"),
        ({"confirmed": 0.50, "declined": 0.25, "unclear": 0.25}, 0.1, heard(hour=7), "unclear"),
        # A weak "no" is not a no.
        ({"confirmed": 0.25, "declined": 0.50, "unclear": 0.25}, 0.1, None, "unclear"),
    ],
)
def test_rules(probabilities, contradiction, time_heard, outcome):
    assert decide(probabilities, contradiction, time_heard, SIX_PM, TODAY).outcome == outcome


def test_confirmed_means_every_check_passed():
    verdict = decide(YES, 0.1, heard(), SIX_PM, TODAY)
    assert [c.name for c in verdict.checks] == [
        "Clear yes",
        "No contradiction",
        "Same day and time",
    ]
    assert all(c.passed for c in verdict.checks)


def test_a_different_time_is_kept_so_we_can_ask_about_it():
    verdict = decide(YES, 0.1, heard(hour=7), SIX_PM, TODAY)
    assert verdict.offered_time == time(19)
    assert verdict.reason == "They can come, but at 7 PM."


async def test_prism_gets_the_question_with_the_reply(fake_sarvam):
    sarvam, client = fake_sarvam(chat=json.dumps(heard()), answer=YES)
    await judge_reply(sarvam, "Kal 6 baje?", "Ho, 6 vajta yete", SIX_PM, TODAY)
    state = client.decision_requests[0]["state"]
    assert state == {"caller_asked": "Kal 6 baje?", "helper_replied": "Ho, 6 vajta yete"}


async def test_no_second_request_when_the_answer_is_not_a_yes(fake_sarvam):
    sarvam, client = fake_sarvam(answer=NO)
    await judge_reply(sarvam, "Kal 6 baje?", "Nahi", SIX_PM, TODAY)
    assert client.chat_requests == []


async def test_the_time_reader_never_sees_the_callers_time(fake_sarvam):
    """It once copied "6 baje" from the question into a bare "haan haan"."""
    sarvam, client = fake_sarvam(chat=json.dumps(heard(hour=None)), answer=YES)
    verdict = await judge_reply(sarvam, "Kal 6 baje aa paoge?", "Haan haan", SIX_PM, TODAY)
    assert "Kal 6 baje" not in json.dumps(client.chat_requests[0]["messages"])
    assert verdict.outcome == "unclear"
