from datetime import date, time

import pytest

from app.when import (
    any_of,
    closest_time,
    keep_what_was_said,
    one_spelling,
    resolve_day,
    say_time,
    to_time,
)

FRIDAY = date(2026, 12, 25)


@pytest.mark.parametrize(
    ("word", "expected"),
    [
        ("aaj", date(2026, 12, 25)),
        ("kal", date(2026, 12, 26)),
        ("parso", date(2026, 12, 27)),
        ("sunday", date(2026, 12, 27)),
        ("friday", date(2027, 1, 1)),
        ("not_stated", None),
    ],
)
def test_day_words_always_point_forward(word, expected):
    assert resolve_day(word, FRIDAY) == expected


@pytest.mark.parametrize(
    ("hour", "minute", "period", "expected"),
    [
        (6, None, "evening", time(18)),
        (6, 30, "morning", time(6, 30)),
        (12, None, "afternoon", time(12)),
        (12, None, "night", time(0)),
        (9, None, "night", time(21)),
        (18, None, "not_stated", time(18)),
        (6, None, "not_stated", None),
        (None, None, "evening", None),
        (25, None, "evening", None),
        (6, 75, "evening", None),
    ],
)
def test_to_time(hour, minute, period, expected):
    assert to_time(hour, minute, period) == expected


def test_a_bare_hour_means_the_one_near_the_plan():
    assert closest_time(6, None, "not_stated", time(18)) == time(18)
    assert closest_time(7, None, "not_stated", time(18)) == time(19)
    assert closest_time(8, None, "not_stated", time(7, 30)) == time(8)


def test_a_stated_period_is_never_overruled():
    assert closest_time(6, None, "morning", time(18)) == time(6)


def test_say_time():
    assert say_time(time(18)) == "6 PM"
    assert say_time(time(18, 30)) == "6:30 PM"


@pytest.mark.parametrize(
    ("reply", "time_words", "hour", "minute", "expected"),
    [
        ("6 baje aaungi", "6 baje", 6, None, (6, None)),
        ("6 नहीं, 7 बजे", "7 बजे", 7, 0, (7, 0)),
        ("७ वाजता येते", "७ वाजता", 7, None, (7, None)),
        ("7:30 ಗಂಟೆಗೆ ಬರ್ತೀನಿ", "7:30 ಗಂಟೆಗೆ", 7, 30, (7, 30)),
        ("saadhe 6 baje", "saadhe 6 baje", 6, 30, (6, 30)),
        ("paune 7 baje", "paune 7 baje", 6, 45, (6, 45)),
        ("6 baje aaungi", "6 baje", 18, 0, (18, 0)),
        ("aath baje aaungi", "aath baje", 8, None, (8, None)),
        # Real mistake: "8 बजे" came back as 6. The number in the reply wins.
        ("जी, 8 बजे पहुंच जाऊंगा।", "8 बजे", 6, 0, (8, None)),
        # Real gap: the quote was right but the hour came back empty.
        ("ಹೌದು, 7:30 ಗಂಟೆಗೆ ಬರ್ತೀನಿ.", "7:30", None, None, (7, 30)),
        # Two numbers and neither fits, so we don't pick one.
        ("7 ya 8 baje", "7 ya 8 baje", 6, None, (None, None)),
        # Words that are not in the reply don't count.
        ("Haan haan", "6 baje", 6, None, (None, None)),
        ("Haan haan", None, 6, None, (None, None)),
    ],
)
def test_the_time_has_to_be_in_the_reply(reply, time_words, hour, minute, expected):
    raw = {"time_words": time_words, "hour": hour, "minute": minute}
    kept = keep_what_was_said(raw | {"day_words": None, "day": "not_stated"}, reply)
    assert (kept["hour"], kept["minute"]) == expected


@pytest.mark.parametrize(
    ("day_words", "expected"), [("कल", "kal"), ("आज", "not_stated"), (None, "not_stated")]
)
def test_the_day_has_to_be_in_the_reply(day_words, expected):
    raw = {"time_words": None, "hour": None, "minute": None, "day_words": day_words, "day": "kal"}
    assert keep_what_was_said(raw, "हां, कल आ जाऊंगी")["day"] == expected


def test_a_letter_can_be_written_in_two_ways():
    """The same word on the screen, but not for the computer."""
    one, other = "त\u095cके", "त\u0921\u093cके"
    assert one != other
    for word in (one, other):
        assert any_of(word).search(one_spelling(one)) and any_of(word).search(one_spelling(other))
