"""Step 1: turn one request into plans the user can check and approve, one for each helper."""

import re
from datetime import date, datetime, time

from pydantic import BaseModel, computed_field

from app.household import ENGLISH, Helper, find_helper, is_named
from app.sarvam import Sarvam
from app.when import (
    DAY_WORDS,
    PERIODS,
    any_of,
    how_often,
    is_quote,
    keep_what_was_said,
    morning_said,
    no_minutes_said,
    one_spelling,
    resolve_day,
    say_time,
    to_time,
)

MOST_JOBS = 4
# What the form and the API take as well.
LONGEST_OCCASION = 60
MOST_PEOPLE = 500
ROLES = ["cook", "maid", "driver", "not_stated"]

SYSTEM = """You read one request from a person in India who wants their house help to come.
The request can be in Hindi, Hinglish, Marathi, English or a mix. Fill in the JSON.

Make one job for each helper the request itself asks for, in the order they are said. Most requests
ask for one helper, so they have one job. The list of helpers only shows their names and work.
Never make a job for a helper the request doesn't ask for. Guests are not a job.
Every job gets only its own time, occasion, people and message, never those of another helper. A day
or a time that is said once for everyone goes into every job.

For each job:
- who_words: the exact words from the request that say who should come, such as a name or
  "driver ko", or null.
- helper_name: the helper's name in Latin letters, or null if no name is said.
- role: cook, maid or driver if said or obvious from the work, else not_stated.
- day_words: the exact words from the request that say the day, or null.
- day: aaj for today, kal for tomorrow, parso for the day after tomorrow, or a weekday.
  such as sunday for "Sunday" or "ravivaar". Use not_stated if no day is said. Never guess a day.
- time_words: the exact words from the request that say when the helper should come, or null.
- hour and minute: the time in time_words, exactly as said. "saadhe" adds minute 30.
  Use null if no arrival time is said. Never guess a time.
- period: the part of the day for that time.
- period_basis: said if the words say it (subah, shaam, PM). from_context if only the
  occasion makes it clear, such as dinner. unknown if you cannot tell, and then use
  not_stated for period.
- occasion: what this helper comes for, in 1 to 5 English words, such as dinner, cleaning or
  station drop. Use null if the request doesn't say it.
- people: how many people are coming, or null.
- message: what else the helper should know, in one short English sentence, such as how many
  people are coming. Use only facts from the request. Never mention money, salary, leave, a
  day or a time. Use null if there is nothing else."""

# The helper must only hear the day and time that the user approved.
CLOCK_TIME = re.compile(r"\d\s*(am|pm|a\.m|p\.m|baje|o'?clock)|\d[:.]\d\d", re.IGNORECASE)

# "Dinner for four" next to "4 people" would say it twice.
NUMBERS = "one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|fifteen|twenty"
FOR_HOW_MANY = re.compile(rf"\s+for\s+(\d+|{NUMBERS})(\s+(people|guests|persons))?$", re.IGNORECASE)

# What people do mean in the morning without saying it.
EARLY = re.compile(r"breakfast|tiffin", re.IGNORECASE)
# And in the evening.
DINNER = re.compile(r"dinner|supper", re.IGNORECASE)
# With one of these next to it, the cook may have to come in the morning. Many say "the afternoon's
# food" for lunch.
OTHER_MEAL = any_of(
    "breakfast, tiffin, tifin, brunch, lunch, nasht, naasht, nasta, naasta, nasto, "
    "ब्रेकफास्ट, टिफिन, टिफ़िन, डब्बा, लंच, नाश्त, नाष्ट, न्याहारी, दोपहर, दुपार, "
    "dopahar, dopeher, dopahr, dupahar, dupar, dupaar, "
    "ಲಂಚ್, ತಿಂಡಿ, ಮಧ್ಯಾಹ್ನ, tindi, thindi, madhyahna, madhyana, "
    "லஞ்ச், டிபன், மதிய, mathiya, madhiya, "
    "లంచ్, టిఫిన్, మధ్యాహ్న, madhyanam, madhyahnam, "
    "লাঞ্চ, নাস্তা, জলখাবার, দুপুর, dupur, jolkhabar, jalkhabar, "
    "લંચ, નાસ્ત, બપોર, bapor, "
    "ലഞ്ച്, പ്രാതൽ, ഉച്ച, prathal, ucha, uchcha, "
    "ਲੰਚ, ਨਾਸ਼ਤ, ਦੁਪਹਿਰ, dupehar, "
    "ଲଞ୍ଚ, ଜଳଖିଆ, ମଧ୍ୟାହ୍ନ, jalakhia"
)
# "9 baje" can be early, to prepare a big dinner.
LAST_DINNER_HOUR = 8

JOB = {
    "type": "object",
    "properties": {
        "who_words": {"type": ["string", "null"]},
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
        "who_words",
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
SCHEMA = {
    "type": "object",
    "properties": {"jobs": {"type": "array", "items": JOB}},
    "required": ["jobs"],
    "additionalProperties": False,
}
# What we go on with if no job was found. Everything in it is still to be asked.
NOTHING_SAID = dict.fromkeys(JOB["required"]) | {
    "role": "not_stated",
    "day": "not_stated",
    "period": "not_stated",
    "period_basis": "unknown",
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


class Plans(BaseModel):
    """One request, with a plan for each helper in it. Each one is approved by itself."""

    jobs: list[Plan]
    # Things the user should look at before calling anyone.
    notes: list[str] = []
    # What the request was typed in, so we can tell the results in the same language.
    language: str = ENGLISH


def build_plans(raw: dict, text: str, helpers: list[Helper], now: datetime) -> Plans:
    found, missed = raw["jobs"], False
    if len(found) > 1:
        # It once made a job for every helper in the list when only one was asked for.
        found = [job for job in found if is_quote(job["who_words"], text)] or found[:1]
        # A job for someone it made up is empty. If there is something in it, it may be real.
        lost = [job for job in raw["jobs"] if job not in found]
        missed = any(is_quote(job["time_words"], text) or job["occasion"] for job in lost)
    found = found or [NOTHING_SAID]
    named = [h for h in helpers if is_named(h, text)]
    # The model sometimes misses a name that is right there in the text.
    if len(found) == len(named) == 1:
        found = [found[0] | {"helper_name": named[0].name}]
    found = [_checked(job, text, helpers) for job in found]

    jobs = [build_plan(job, helpers, now) for job in found[:MOST_JOBS]]
    notes = ["I may have missed someone. Please check."] if missed else []
    if len(found) > MOST_JOBS:
        notes.append(f"I can plan {MOST_JOBS} helpers at a time. Ask me for the others after this.")
    planned = {job.helper.id for job in jobs if job.helper}
    for helper in named:
        if helper.id not in planned:
            notes.append(f"You also said {helper.name}, but I have no plan for them.")
    notes += _planned_twice(jobs) + _shared_times(found[:MOST_JOBS], jobs, text)
    return Plans(jobs=jobs, notes=notes)


def _checked(job: dict, text: str, helpers: list[Helper]) -> dict:
    # Now and then it writes "null" or the name of a field instead of an answer.
    job = {name: None if value in ("null", *job) else value for name, value in job.items()}
    # The words it quoted say more than the name it wrote next to them.
    if is_quote(job["who_words"], text):
        quoted = [h for h in helpers if is_named(h, job["who_words"])]
        if len(quoted) == 1:
            job["helper_name"] = quoted[0].name
    job = keep_what_was_said(job, text)
    if job["minute"] and no_minutes_said(job["time_words"], text):
        job["minute"] = 0
    if job["period_basis"] != "said" and _is_dinner_only(job, text, helpers):
        job |= {"period": "evening", "period_basis": "from_context"}
    return job


def _is_dinner_only(job: dict, text: str, helpers: list[Helper]) -> bool:
    """If anything speaks against the evening, we ask. The model can miss a word that was said, so
    we look in the whole request and not only in its answer."""
    occasion = job["occasion"] or ""
    if not DINNER.search(occasion) or not 1 <= (job["hour"] or 0) <= LAST_DINNER_HOUR:
        return False
    if morning_said(text) or OTHER_MEAL.search(one_spelling(f"{occasion} {text}")):
        return False
    # The maid may well clean in the morning, for a dinner in the evening.
    helper = find_helper(helpers, job["helper_name"], job["role"])
    return helper is not None and "maid" not in (helper.role, job["role"])


def _planned_twice(jobs: list[Plan]) -> list[str]:
    """Morning and evening are fine. But "Lakshmi 5 baje. Lakshmi 4 baje" can also be a correction,
    and then we have the old time and the new one."""
    names = [job.helper.name for job in jobs if job.helper]
    return [
        f"I have {names.count(name)} plans for {name}. If one of them is wrong, don't call for it."
        for name in dict.fromkeys(names)
        if names.count(name) > 1
    ]


def _shared_times(found: list[dict], jobs: list[Plan], text: str) -> list[str]:
    """One "6 baje" can be meant for everyone, or the model gave it to the wrong helper too."""
    sharing: dict[time, list[int]] = {}
    for index, job in enumerate(jobs):
        if job.helper and job.arrive_at:
            sharing.setdefault(job.arrive_at, []).append(index)
    notes = []
    for clock, those in sharing.items():
        said = {found[index]["time_words"] for index in those}
        # "6 baje" and "shaam 6 baje" can be the same words in the request.
        said = {words for words in said if not any(w != words and w in words for w in said)}
        names = list(dict.fromkeys(jobs[index].helper.name for index in those))
        if len(names) > max(1, sum(how_often(words, text) for words in said)):
            who = f"{', '.join(names[:-1])} and {names[-1]}"
            notes.append(f"You said {say_time(clock)} once, so I used it for {who}.")
    return notes


def build_plan(raw: dict, helpers: list[Helper], now: datetime) -> Plan:
    """Turn one job into a real plan. No model is used here."""
    message = raw["message"] or ""
    if CLOCK_TIME.search(message):
        message = ""

    helper = find_helper(helpers, raw["helper_name"], raw["role"])
    day = resolve_day(raw["day"], now.date())
    clock = to_time(raw["hour"], raw["minute"], raw["period"])
    # A morning that nobody said is only a guess. It once sent for the cook at 6 AM, for dinner.
    guessed = raw["period_basis"] == "from_context" and not EARLY.search(raw["occasion"] or "")
    if clock and guessed and clock.hour < 12:
        clock = None
    people = raw["people"] if raw["people"] and 0 < raw["people"] <= MOST_PEOPLE else None
    plan = Plan(
        helper=helper,
        day=day,
        arrive_at=clock,
        occasion=_occasion(raw["occasion"], people),
        people=people,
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
    occasion = FOR_HOW_MANY.sub("", occasion) if occasion and people else occasion
    return occasion[:LONGEST_OCCASION].strip() if occasion else None


async def make_plans(sarvam: Sarvam, text: str, helpers: list[Helper], now: datetime) -> Plans:
    names = ", ".join(f"{h.name} ({h.role})" for h in helpers)
    for _ in range(2):  # Now and then it finds nobody in a clear request, so we ask once more.
        raw = await sarvam.extract(
            "helper_requests", SYSTEM, f"Helpers: {names}\n\nRequest: {text}", SCHEMA
        )
        if raw["jobs"]:
            break
    return build_plans(raw, text, helpers, now)
