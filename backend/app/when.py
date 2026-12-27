"""Dates and times. Plain code decides these, never the model."""

import re
import unicodedata
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from app.phrases import PHRASES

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


def keep_what_was_said(raw: dict, text: str) -> dict:
    """The model has to quote the words it read. Drop anything it can't back up.

    We need this because it once read "8 baje" as 6, and once made up a day.
    """
    kept = dict(raw)
    if not is_quote(raw["day_words"], text):
        kept["day"] = "not_stated"
    if "period_words" in raw and not is_quote(raw["period_words"], text):
        kept["period"] = "not_stated"
    if not is_quote(raw["time_words"], text):
        kept["hour"] = kept["minute"] = None
        return kept

    # \d and int() also understand digits like ६ and ೬.
    numbers = [
        (int(hour), int(minute) if minute else None)
        for hour, minute in re.findall(r"(\d{1,2})(?:[:.](\d{2}))?", raw["time_words"])
    ]
    if not numbers:
        return kept  # The time was said in words, like "aath baje".
    for hour, minute in numbers:
        if raw["hour"] is None:
            break
        if (raw["hour"] - hour) % 12 == 0:
            kept["minute"] = raw["minute"] if minute is None else minute
            return kept
        # "paune 7" is 6:45.
        if minute is None and raw["minute"] == 45 and (raw["hour"] + 1 - hour) % 12 == 0:
            return kept
    if len(numbers) == 1 and not raw["minute"]:
        kept["hour"], kept["minute"] = numbers[0]
    else:
        kept["hour"] = kept["minute"] = None
    return kept


PARTS_OF_THE_DAY = "|".join(part for words in PHRASES.values() for part in words.periods)
O_CLOCK = "baje|bje|vajta|am|pm|o'?clock|बजे|वाजता|ಗಂಟೆಗೆ|மணிக்கு|గంటలకు|টায়|વાગ્યે|മണിക്ക്|ਵਜੇ|ଟାରେ"
# "9 baje" or "संध्याकाळी 6 वाजता" and nothing else, so it is sharp.
SHARP = re.compile(
    rf"((at|{PARTS_OF_THE_DAY}|വൈകിട്ട്|সন্ধ্যা) )?\d{{1,2}} ?({O_CLOCK})?", re.IGNORECASE
)
# "Saadhe 6" is half past 6. Kannada, Tamil, Telugu and Malayalam say it after the 6, and then it
# isn't SHARP any more.
PART_OF_AN_HOUR = re.compile(
    "sa+dh?e|sa+va|sawa|pa+u?ne|pavne|साढ़?े|साडे|सव्वा|सवा|पौने|पावणे|half|quarter|past|minute|मिनट|"
    "সাড়ে|সওয়া|সোয়া|পৌনে|સાડા|સવા|પોણા|ਸਾਢੇ|ਸਵਾ|ਪੌਣੇ|ସାଢ଼?େ|ସୱା|ପଉଣେ|ପୌଣେ",
    re.IGNORECASE,
)


def no_minutes_said(time_words: str, text: str) -> bool:
    """The model once read "9 बजे" as 9:30. If "saadhe" or the like is anywhere in the request, we
    leave its minutes alone."""
    plain = one_spelling(text)
    return bool(SHARP.fullmatch(one_spelling(time_words))) and not PART_OF_AN_HOUR.search(plain)


def one_spelling(text: str) -> str:
    return " ".join(unicodedata.normalize("NFC", text).casefold().split())


def any_of(words: str) -> re.Pattern[str]:
    """Finds words that start like one of these. Use it on text that went through `one_spelling`."""
    return re.compile(
        "|".join(
            # \b sees an end inside many Indian words, so there we look everywhere.
            rf"\b{re.escape(word)}" if word.isascii() else re.escape(one_spelling(word))
            for word in words.split(", ")
        )
    )


# In all our languages, and as people type it in English letters.
_MORNING = any_of(
    ", ".join(words.periods[0] for words in PHRASES.values()) + ", "
    "morning, "
    "सवेर, सबेर, तड़के, तडके, भोर, प्रातः, subah, subha, subeh, savere, savera, sawere, sawera, "
    "saware, sabere, sabera, swere, sver, tadke, tarke, bhor, "
    "सकाळ, पहाट, sakal, sakaal, sakkal, pahat, pahaat, "
    "ಬೆಳಗ, ಬೆಳಿಗ್ಗ, ಮುಂಜಾನೆ, belag, belig, bellig, munjane, munjaane, "
    "காலை, விடிய, kalai, kaalai, vidiya, "
    "పొద్దు, ఉదయ, తెల్లవారు, poddu, poddhu, udaya, udhaya, tellavar, "
    "ভোর, প্রভাত, sokal, shokal, shokaal, "
    "સવાર, વહેલ, પરોઢ, savar, savaar, vahel, "
    "പുലർ, കാലത്ത്, ravile, raavile, pular, "
    "ਸਵੇਰ, ਤੜਕ, ସକାଳ, ଭୋର"
)
_AM = re.compile(r"\d ?a\.?m\b")


def morning_said(text: str) -> bool:
    """Anywhere in the request, for anyone. Taking one too many for a morning only means we ask."""
    text = one_spelling(text)
    return bool(_MORNING.search(text) or _AM.search(text))


def is_quote(words: str | None, text: str) -> bool:
    return bool(words and words.strip()) and one_spelling(words) in one_spelling(text)


def how_often(words: str, text: str) -> int:
    return one_spelling(text).count(one_spelling(words))


def now_ist() -> datetime:
    return datetime.now(IST)


def say_time(value: time) -> str:
    clock = value.strftime("%I:%M %p").lstrip("0")
    return clock.replace(":00", "")
