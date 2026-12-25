"""Step 2: did the helper really agree?

Prism judges the reply. sarvam-105b only reads out the time the helper said. Plain code
makes the final call, and "confirmed" needs every check to pass.
"""

from datetime import date, datetime, time
from enum import StrEnum

from pydantic import BaseModel

from app.sarvam import Sarvam
from app.when import DAY_WORDS, PERIODS, closest_time, resolve_day, say_time

# Starting values. They get tuned on evals/replies_dev.json, never on the final test set.
CONFIRM_AT = 0.85
DECLINE_AT = 0.60
# Lower than CONFIRM_AT because a different day or time is never booked, only passed on.
OFFER_AT = 0.60
CONTRADICTION_AT = 0.50

QUESTIONS = {
    "answer": {
        "type": "choice",
        "instructions": (
            "A caller asked a house helper in India to come to work. "
            "Based only on the helper's reply, what is their final answer?"
        ),
        "criteria": {
            "confirmed": (
                "The helper firmly commits to coming, at the asked time or at another definite "
                "time, with no condition and no doubt"
            ),
            "declined": "The helper says they cannot or will not come, even if they said yes first",
            "unclear": (
                "The helper is vague, will see or think about it, will only try, sets a condition, "
                "or just makes a polite sound without committing"
            ),
        },
    },
    "contradiction": {
        "type": "noul",
        "instructions": (
            "Does the helper's reply contradict itself about whether they will come, such as "
            "saying yes and then no? Offering a different time is not a contradiction."
        ),
    },
}

# The caller's question is left out on purpose. When the model could see it, it copied the
# caller's time into a bare "haan haan" and we got a false "confirmed".
TIME_SYSTEM = """You get one reply from a house helper in India who was asked to come to work.
Fill in the JSON using only words that are in the reply.

- hour and minute: the time the helper says they WILL come, exactly as they said it.
  "6 vajta" is hour 6. Ignore a time they reject: in "6 nahi, 7 baje" the hour is 7.
  Use null if the reply has no time in it.
- period: the part of the day, only if the reply says it. Otherwise not_stated.
- day: the day the helper says they WILL come. aaj for today, kal (Marathi: udya) for
  tomorrow, parso (Marathi: parva) for the day after tomorrow, or a weekday. Ignore a day
  they reject. Use not_stated if the reply has no day in it."""

TIME_SCHEMA = {
    "type": "object",
    "properties": {
        "hour": {"type": ["integer", "null"]},
        "minute": {"type": ["integer", "null"]},
        "period": {"type": "string", "enum": PERIODS},
        "day": {"type": "string", "enum": DAY_WORDS},
    },
    "required": ["hour", "minute", "period", "day"],
    "additionalProperties": False,
}


class Outcome(StrEnum):
    CONFIRMED = "confirmed"
    DECLINED = "declined"
    UNCLEAR = "unclear"
    COUNTER_OFFER = "counter_offer"


class Check(BaseModel):
    name: str
    passed: bool
    detail: str


class Verdict(BaseModel):
    outcome: Outcome
    reason: str
    checks: list[Check]
    probabilities: dict[str, float]
    offered_day: date | None = None
    offered_time: time | None = None


def decide(
    probabilities: dict[str, float],
    contradiction: float,
    heard: dict | None,
    planned: datetime,
    today: date,
) -> Verdict:
    """The rules. `heard` is the day and time we heard, or None if we never had to look."""
    label = max(probabilities, key=probabilities.get)
    score = probabilities[label]
    clear_yes = label == "confirmed" and score >= CONFIRM_AT
    consistent = contradiction < CONTRADICTION_AT
    checks = [
        Check(name="Clear yes", passed=clear_yes, detail=f"Prism: {score:.0%} {label}"),
        Check(
            name="No contradiction",
            passed=consistent,
            detail=f"Prism: {contradiction:.0%} chance the reply contradicts itself",
        ),
    ]

    def verdict(outcome: Outcome, reason: str, **offer) -> Verdict:
        return Verdict(
            outcome=outcome, reason=reason, checks=checks, probabilities=probabilities, **offer
        )

    if label == "declined" and score >= DECLINE_AT:
        return verdict(Outcome.DECLINED, "They said they can't come.")
    if label != "confirmed":
        return verdict(Outcome.UNCLEAR, "They didn't give a clear yes or no.")
    if not consistent:
        return verdict(Outcome.UNCLEAR, "They said two different things.")

    heard = heard or {"hour": None, "minute": None, "period": "not_stated", "day": "not_stated"}
    planned_time = planned.time()
    offered_time = None
    if heard["hour"] is not None:
        offered_time = closest_time(heard["hour"], heard["minute"], heard["period"], planned_time)
    # A helper who doesn't name a day is talking about the day we asked for.
    offered_day = resolve_day(heard["day"], today) or planned.date()
    offer = {"offered_day": offered_day, "offered_time": offered_time}
    other_day = offered_day != planned.date()
    other_time = offered_time not in (None, planned_time)

    if not clear_yes and not (score >= OFFER_AT and (other_day or other_time)):
        return verdict(Outcome.UNCLEAR, "It sounded like a yes, but not a sure one.")
    if other_day:
        day_name = f"{offered_day:%A}"
        checks.append(Check(name="Same day and time", passed=False, detail=f"They said {day_name}"))
        return verdict(Outcome.COUNTER_OFFER, f"They can come, but on {day_name}.", **offer)
    if offered_time is None:
        checks.append(
            Check(name="Same day and time", passed=False, detail="They didn't say a time")
        )
        return verdict(Outcome.UNCLEAR, "They said yes, but didn't repeat the time.")

    detail = f"Asked for {say_time(planned_time)}, they said {say_time(offered_time)}"
    checks.append(Check(name="Same day and time", passed=not other_time, detail=detail))
    if other_time:
        reason = f"They can come, but at {say_time(offered_time)}."
        return verdict(Outcome.COUNTER_OFFER, reason, **offer)
    return verdict(Outcome.CONFIRMED, f"They will come at {say_time(planned_time)}.", **offer)


async def judge_reply(
    sarvam: Sarvam, question: str, reply: str, planned: datetime, today: date
) -> Verdict:
    # Prism does get the question, because "haan" alone means nothing.
    conversation = {"caller_asked": question, "helper_replied": reply}
    answers = await sarvam.decide(conversation, QUESTIONS)
    probabilities = dict(answers["answer"].probabilities)
    contradiction = answers["contradiction"].noul

    heard = None
    if max(probabilities, key=probabilities.get) == "confirmed":
        heard = await sarvam.extract("agreed_time", TIME_SYSTEM, f"Reply: {reply}", TIME_SCHEMA)
    return decide(probabilities, contradiction, heard, planned, today)
