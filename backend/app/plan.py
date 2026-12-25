"""Step 1: turn one request into a plan the user can check and approve."""

import re
from datetime import date, datetime, time

from pydantic import BaseModel, computed_field

from app.household import Helper, find_helper
from app.sarvam import Sarvam
from app.when import DAY_WORDS, PERIODS, keep_what_was_said, resolve_day, say_time, to_time

ROLES = ["cook", "maid", "driver", "not_stated"]

SYSTEM = """You read one request from a person in India who wants their house help to come.
The request can be in Hindi, Hinglish, Marathi, English or a mix. Fill in the JSON.

- helper_name: the helper's name in Latin letters, or null if no name is said.
- role: cook, maid or driver if said or obvious from the work, else not_stated.
- day_words: the exact words from the request that say the day, or null.
- day: aaj for today, kal for tomorrow, parso for the day after tomorrow, or a weekday.
  Use not_stated if no day is said. Never guess a day.
- time_words: the exact words from the request that say when the helper should come, or null.
- hour and minute: the time in time_words, exactly as said. "saadhe" adds minute 30.
  Use null if no arrival time is said. Never guess a time.
- period: the part of the day for that time.
- period_basis: said if the words say it (subah, shaam, PM). from_context if only the
  occasion makes it clear, such as dinner. unknown if you cannot tell, and then use
  not_stated for period.
- occasion: what it is for, in 2 to 5 English words, or null.
- people: how many people are coming, or null.
- message: what else the helper should know, in one short English sentence, such as how many
  people are coming. Use only facts from the request. Never mention money, salary, leave, a
  day or a time. Use null if there is nothing else."""

# The helper must only hear the day and time that the user approved.
CLOCK_TIME = re.compile(r"\d\s*(am|pm|a\.m|p\.m|baje|o'?clock)|\d[:.]\d\d", re.IGNORECASE)

# "Dinner for four" next to "4 people" would say it twice.
NUMBERS = "one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|fifteen|twenty"
FOR_HOW_MANY = re.compile(rf"\s+for\s+(\d+|{NUMBERS})(\s+(people|guests|persons))?$", re.IGNORECASE)

SCHEMA = {
    "type": "object",
    "properties": {
        "helper_name": {"type": ["string", "null"]},
        "role": {"type": "string", "enum": ROLES},
        "day_words": {"type": ["string", "null"]},
        "day": {"type": "string", "enum": DAY_WORDS},
        "time_words": {"type": ["string", "null"]},
        "hour": {"type": ["integer", "null"]},
        "minute": {"type": ["integer", "null"]},
        "period": {"type": "string", "enum": PERIODS},
        "period_basis": {"type": "string", "enum": ["said", "from_context", "unknown"]},
        "occasion": {"type": ["string", "null"]},
        "people": {"type": ["integer", "null"]},
        "message": {"type": ["string", "null"]},
    },
    "required": [
        "helper_name",
        "role",
        "day_words",
        "day",
        "time_words",
        "hour",
        "minute",
        "period",
        "period_basis",
        "occasion",
        "people",
        "message",
    ],
    "additionalProperties": False,
}


class Plan(BaseModel):
    """Empty fields are things we still have to ask. We never fill them with a guess."""

    helper: Helper | None = None
    day: date | None = None
    arrive_at: time | None = None
    occasion: str | None = None
    people: int | None = None
    message: str = ""
    assumptions: list[str] = []
    questions: list[str] = []
    # True if Sarvam was not reachable and this is the saved answer to the sample request.
    saved: bool = False

    @computed_field
    @property
    def ready(self) -> bool:
        return not self.questions


def build_plan(raw: dict, text: str, helpers: list[Helper], now: datetime) -> Plan:
    """Turn what the model read into a real plan. No model is used here."""
    raw = keep_what_was_said(raw, text)
    # The model sometimes misses a name that is right there in the text.
    named = [h.name for h in helpers if h.name.lower() in text.lower()]
    if len(named) == 1:
        raw["helper_name"] = named[0]
    message = raw["message"] or ""
    if CLOCK_TIME.search(message):
        message = ""

    helper = find_helper(helpers, raw["helper_name"], raw["role"])
    day = resolve_day(raw["day"], now.date())
    clock = to_time(raw["hour"], raw["minute"], raw["period"])
    plan = Plan(
        helper=helper,
        day=day,
        arrive_at=clock,
        occasion=_occasion(raw["occasion"], raw["people"]),
        people=raw["people"],
        message=message,
    )

    if helper is None and raw["helper_name"]:
        plan.questions.append(
            f"{raw['helper_name']} is not in your helper list. Who should I call?"
        )
    elif helper is None:
        plan.questions.append("Who should I call?")
    elif not raw["helper_name"]:
        plan.assumptions.append(
            f"You didn't name anyone, so I picked {helper.name}, your {helper.role}."
        )

    if day is None:
        plan.questions.append("Which day should they come?")

    if raw["hour"] is None:
        plan.questions.append("What time should they come?")
    elif clock is None:
        plan.questions.append(f"Is {raw['hour']} in the morning or the evening?")
    elif raw["period_basis"] == "from_context":
        plan.assumptions.append(f"I took the time as {say_time(clock)}.")

    if day and clock and datetime.combine(day, clock, tzinfo=now.tzinfo) <= now:
        plan.questions.append("That time has already passed. When should they come?")
    return plan


def _occasion(occasion: str | None, people: int | None) -> str | None:
    return FOR_HOW_MANY.sub("", occasion) if occasion and people else occasion


async def make_plan(sarvam: Sarvam, text: str, helpers: list[Helper], now: datetime) -> Plan:
    names = ", ".join(f"{h.name} ({h.role})" for h in helpers)
    raw = await sarvam.extract(
        "helper_request", SYSTEM, f"Helpers: {names}\n\nRequest: {text}", SCHEMA
    )
    return build_plan(raw, text, helpers, now)
