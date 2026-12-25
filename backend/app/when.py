"""Dates and times. Plain code decides these, never the model."""

from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")
WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
DAY_WORDS = ["aaj", "kal", "parso", *WEEKDAYS, "not_stated"]
PERIODS = ["morning", "afternoon", "evening", "night", "not_stated"]


def resolve_day(word: str, today: date) -> date | None:
    """Turn a day word into a date.

    "kal" can mean yesterday or tomorrow, and "parso" works the same way. You can only
    ask a helper to come in the future, so here they always point forward.
    """
    if word in ("aaj", "kal", "parso"):
        return today + timedelta(days=("aaj", "kal", "parso").index(word))
    if word in WEEKDAYS:
        days_ahead = (WEEKDAYS.index(word) - today.weekday()) % 7
        return today + timedelta(days=days_ahead or 7)
    return None


def to_time(hour: int | None, minute: int | None, period: str) -> time | None:
    """Turn "6" and "evening" into 18:00. Returns None if it could be morning or evening."""
    if hour is None or not 0 <= hour <= 23 or not 0 <= (minute or 0) <= 59:
        return None
    minute = minute or 0
    if hour > 12 or hour == 0:
        return time(hour, minute)
    if period == "morning":
        return time(hour % 12, minute)
    if period == "afternoon":
        return time(hour % 12 + 12, minute)
    if period == "evening":
        return time(hour % 12 + 12, minute)
    if period == "night":
        # 9 at night is 21:00, but 12, 1, 2 and 3 at night are after midnight.
        return time(hour % 12 if hour in (12, 1, 2, 3) else hour + 12, minute)
    return None


def closest_time(hour: int, minute: int | None, period: str, planned: time) -> time | None:
    """What time did the helper mean? Helpers say "6 baje", so without a word like
    "subah" we pick the reading that is closest to the time we asked for."""
    stated = to_time(hour, minute, period)
    if stated or not 1 <= hour <= 12 or not 0 <= (minute or 0) <= 59:
        return stated
    planned_minutes = planned.hour * 60 + planned.minute
    options = [time(hour % 12, minute or 0), time(hour % 12 + 12, minute or 0)]
    return min(options, key=lambda t: abs(t.hour * 60 + t.minute - planned_minutes))


def now_ist() -> datetime:
    return datetime.now(IST)


def say_time(value: time) -> str:
    clock = value.strftime("%I:%M %p").lstrip("0")
    return clock.replace(":00", "")
