from datetime import date, time

import pytest

from app.when import closest_time, resolve_day, say_time, to_time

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
