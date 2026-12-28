"""Step 2: did the helper really agree?

Prism judges the reply. sarvam-105b only reads out the time the helper said. Plain code
makes the final call, and "confirmed" needs every check to pass.
"""

from datetime import date, datetime, time
from enum import StrEnum

from pydantic import BaseModel

from app.maybe import late_word, maybe_word
from app.meanings import (
    asks_back,
    may_offer,
    only_yes,
    promised_at,
    promised_time,
    proposed_at,
    proposed_time,
    says_they_come,
    says_yes_to,
    waits_for_an_answer,
)
from app.sarvam import Sarvam
from app.when import (
    DAY_WORDS,
    PERIODS,
    closest_time,
    keep_what_was_said,
    resolve_day,
    say_time,
)

# Starting values. They get tuned on evals/replies_dev.json, never on the final test set.
CONFIRM_AT = 0.85
DECLINE_AT = 0.60
# Lower than CONFIRM_AT because a different day or time is never booked, only passed on.
OFFER_AT = 0.60
CONTRADICTION_AT = 0.50
OTHER_TIME_AT = 0.50
MAYBE_AT = 0.50
NO_MORE_CALLS_AT = 0.50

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
    # Two ways to ask the same thing. Each one catches answers in some languages that the other
    # one misses, and neither took a real yes for a maybe.
    "holds_back": {
        "type": "noul",
        "instructions": (
            "Does the helper hold back instead of promising to come? They hold back if they say "
            "in any language that they will see, look, check, think or try, or that they will "
            "come only if something works out. Saying a time does not change that: 'ok, let's "
            "see at 6' still holds back. A plain 'yes, I will come at 6' does not, and neither "
            "does a plain no."
        ),
    },
    "maybe": {
        "type": "noul",
        "instructions": (
            "Is there any 'if', 'maybe', 'I'll try' or 'let's see' in the helper's reply, in any "
            "Indian language or spelling? For example: ho saka to, agar, shayad, jamla tar, "
            "aadre, mudinja, kudirite, parle, bane to, pattiyal, ho sakeya tan, hele. 'Yes, I "
            "will come at 6', 'ok, 6 o'clock' and a plain no have none of these."
        ),
    },
    "other_time": {
        "type": "noul",
        "instructions": (
            "Does the helper offer to come on a different day or at a different time than the "
            "caller asked for?"
        ),
    },
    "no_more_calls": {
        "type": "noul",
        "instructions": "Does the helper ask not to be phoned again, or to stop these calls?",
    },
}

# The caller's question is left out on purpose. When the model could see it, it copied the
# caller's time into a bare "haan haan" and we got a false "confirmed".
TIME_SYSTEM = """You get one reply from a house helper in India who was asked to come to work.
Read the time and the day the helper says they WILL come. Fill in the JSON.

Always copy the exact words from the reply first, then say what they mean. If the reply has no
such words, use null for the words. Most replies have no day in them.

- time_words: the words with the clock time. If they reject one time and offer another, copy
  only the one they offer.
- hour and minute: the time in time_words, as numbers. Numbers are often written as words, so
  "छह बजे", "aath baje" and "ஆறு மணிக்கு" are hour 6, 8 and 6. minute is null if they didn't say
  minutes. "साढ़े छह" is 6 and 30, "सवा छह" is 6 and 15, "पौने सात" is 6 and 45. If there is no
  time_words, both are null.
- period_words and period: the part of the day, or null and not_stated.
- day_words and day: aaj for today, kal (Marathi: udya) for tomorrow, parso (Marathi: parva)
  for the day after tomorrow, or a weekday. Ignore a day they reject. If the reply has no day,
  use null and not_stated."""

_WORDS = {"type": ["string", "null"]}
TIME_SCHEMA = {
    "type": "object",
    "properties": {
        "time_words": _WORDS,
        "hour": {"type": ["integer", "null"]},
        "minute": {"type": ["integer", "null"]},
        "period_words": _WORDS,
        "period": {"type": "string", "enum": PERIODS},
        "day_words": _WORDS,
        "day": {"type": "string", "enum": DAY_WORDS},
    },
    "required": [
        "time_words",
        "hour",
        "minute",
        "period_words",
        "period",
        "day_words",
        "day",
    ],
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
    # A sure yes with no contradiction, whatever day and time it was for.
    firm: bool = False
    offered_day: date | None = None
    offered_time: time | None = None
    # A clear yes, but not one to the exact time. The user can still accept it.
    can_accept: bool = False
    # And a shaky one: nothing more than "haan haan", or they may be late.
    shaky: bool = False
    # The helper wants no more calls. We have to respect that, whatever else they said.
    asked_not_to_call: bool = False
    # We have their words, but couldn't ask Sarvam what they mean. Only after a real call.
    unchecked: bool = False
    # True if Sarvam was not reachable and this is a saved answer to a demo line.
    saved: bool = False

    @property
    def settled(self) -> bool:
        """A sure yes to an exact time. If the user agrees too, there is nothing left to ask."""
        return self.firm and self.offered_time is not None


def _offered(heard: dict | None, planned: datetime, today: date) -> tuple[date, time | None] | None:
    """Another day or time than the one we asked for."""
    if not heard:
        return None
    clock = None
    if heard["hour"] is not None:
        clock = closest_time(heard["hour"], heard["minute"], heard["period"], planned.time())
    day = resolve_day(heard["day"], today) or planned.date()
    same = day == planned.date() and clock in (None, planned.time())
    return None if same else (day, clock)


def decide(
    probabilities: dict[str, float],
    contradiction: float,
    other_time_score: float,
    heard: dict | None,
    planned: datetime,
    today: date,
    maybe: str | None = None,
    late: str | None = None,
    bare: bool = False,
    said_before: bool = False,
    comes: bool = False,
    promised: bool = False,
    proposed: bool = False,
    known: bool = False,
    waits: bool = False,
) -> Verdict:
    """The rules. `heard` is the day and time we heard, or None if we never had to look.
    `maybe` says why it is no promise, whatever else they said. `late` is a word like "late" in
    the reply. `bare` is a yes and nothing else.
    `said_before` means that this day and time was their own offer in the call before. Then "I'll
    come" is enough, and that is `comes`.
    `promised` means that "I'll come" stands right after the day or time we heard,
    and `proposed` the same for "will that do?".
    `known` means that our own code read the time, and knows every word of the reply.
    `waits` means that they asked if it's OK. Another time is then only fixed in one more call,
    because they never hear what the user says to us."""
    label = max(probabilities, key=probabilities.get)
    score = probabilities[label]
    clear_yes = label == "confirmed" and score >= CONFIRM_AT and not maybe
    no_promise = maybe if label == "confirmed" else None
    consistent = contradiction < CONTRADICTION_AT
    checks = [
        Check(
            name="Clear yes",
            passed=clear_yes,
            detail=no_promise or f"Prism: {score:.0%} {label}",
        ),
        Check(
            name="No contradiction",
            passed=consistent,
            detail=f"Prism: {contradiction:.0%} chance the reply contradicts itself",
        ),
    ]

    def verdict(outcome: Outcome, reason: str, **more) -> Verdict:
        return Verdict(
            outcome=outcome,
            reason=reason,
            checks=checks,
            probabilities=probabilities,
            **({"firm": clear_yes and consistent} | more),
        )

    # "7 nahi, 8 vajta yete" is a no to 7 and an offer for 8. Prism often only hears the no. We pass
    # the offer on if Prism or our own code sees it too, and it books nothing by itself.
    offered = _offered(heard, planned, today)
    waits = waits or proposed
    asked = "They asked if another {} is OK"
    sees_offer = known or promised or proposed or other_time_score >= OTHER_TIME_AT
    # Between a no to 6 and "will 7 do?" Prism sometimes can't choose, and calls it unclear.
    partly_no = label == "declined" or (label == "unclear" and known)
    if partly_no and offered and sees_offer and consistent and not maybe:
        day, clock = offered
        other_day = day != planned.date()
        unclear = 1 - probabilities["confirmed"] - probabilities["declined"]
        # Without an "I'll come" next to it, we ask them once more before anyone is booked.
        sure = promised and round(unclear, 4) <= 1 - CONFIRM_AT and not late and not waits
        what = "day" if other_day else "time"
        detail = asked.format(what) if waits else f"They offered another {what}, not ours"
        checks[0] = Check(name="Clear yes", passed=sure, detail=detail)
        other = f"{day:%A}" if other_day else say_time(clock)
        checks.append(Check(name="Same day and time", passed=False, detail=f"They said {other}"))
        reason = f"They can come, but {'on' if other_day else 'at'} {other}."
        offer = {"offered_day": day, "offered_time": clock}
        return verdict(Outcome.COUNTER_OFFER, reason, firm=sure, **offer)
    if label == "declined" and score >= DECLINE_AT:
        return verdict(Outcome.DECLINED, "They said they can't come.")
    if label != "confirmed":
        return verdict(Outcome.UNCLEAR, "They didn't give a clear yes or no.")
    if not consistent:
        return verdict(Outcome.UNCLEAR, "They said two different things.")
    if maybe:
        return verdict(Outcome.UNCLEAR, "It sounded like a yes, but it was only a maybe.")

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

    # And "6 nahi, 8 vajta yete" is as much a yes as a no, so neither gets a high score.
    if not clear_yes and not ((known or score >= OFFER_AT) and (other_day or other_time)):
        return verdict(Outcome.UNCLEAR, "It sounded like a yes, but not a sure one.")
    if late and not (other_day or other_time):
        # Also if they said the time: "7 baje aaungi, thoda late hoga" is not a yes to 7.
        detail = f"They said “{late}”"
        checks.append(Check(name="Same day and time", passed=False, detail=detail))
        reason = "They said yes, but they may be late."
        return verdict(Outcome.UNCLEAR, reason, can_accept=True, shaky=True)
    if (other_day or other_time) != (known or other_time_score >= OTHER_TIME_AT):
        # sarvam-105b and Prism heard different things, so we don't trust either.
        checks.append(
            Check(name="Same day and time", passed=False, detail="Our two checks disagree")
        )
        return verdict(Outcome.UNCLEAR, "I'm not sure which time they meant.")
    if other_day or other_time:
        # "Not at 6, at 7" is partly a no, but only to the time we asked for. So here it counts how
        # much of the answer is unclear. And if they may be late, 7 isn't settled either.
        unclear = 1 - probabilities["confirmed"] - probabilities.get("declined", 0)
        offer["firm"] = unclear <= 1 - CONFIRM_AT and not late and not waits
        if waits:
            detail = asked.format("day" if other_day else "time")
            checks[0] = Check(name="Clear yes", passed=False, detail=detail)
        elif offer["firm"] and not clear_yes:
            detail = f"Prism: {unclear:.0%} chance it's unclear"
            checks[0] = Check(name="Clear yes", passed=True, detail=detail)
    if other_day:
        day_name = f"{offered_day:%A}"
        checks.append(Check(name="Same day and time", passed=False, detail=f"They said {day_name}"))
        return verdict(Outcome.COUNTER_OFFER, f"They can come, but on {day_name}.", **offer)
    if offered_time is None and said_before and comes and not bare:
        detail = f"They offered {say_time(planned_time)} in the call before"
        checks.append(Check(name="Same day and time", passed=True, detail=detail))
        return verdict(Outcome.CONFIRMED, f"They will come at {say_time(planned_time)}.")
    if offered_time is None:
        checks.append(
            Check(name="Same day and time", passed=False, detail="They didn't say a time")
        )
        reason = "They said yes, but didn't repeat the time."
        return verdict(Outcome.UNCLEAR, reason, can_accept=True, shaky=bare)

    detail = f"Asked for {say_time(planned_time)}, they said {say_time(offered_time)}"
    checks.append(Check(name="Same day and time", passed=not other_time, detail=detail))
    if other_time:
        reason = f"They can come, but at {say_time(offered_time)}."
        return verdict(Outcome.COUNTER_OFFER, reason, **offer)
    return verdict(Outcome.CONFIRMED, f"They will come at {say_time(planned_time)}.", **offer)


def not_a_question(verdict: Verdict) -> None:
    """ "Haan, 6 baje aa jaogi?" asks something back. It is never a yes, and gets no OK button.

    Both models once took exactly that for a yes. An offer like "7 baje aaun?" stays an offer.
    """
    if verdict.outcome != Outcome.CONFIRMED and not verdict.can_accept:
        return
    verdict.outcome = Outcome.UNCLEAR
    verdict.reason = "They asked a question, so it isn't a yes yet."
    verdict.firm = verdict.can_accept = verdict.shaky = False
    verdict.checks[0] = Check(name="Clear yes", passed=False, detail="It was a question")


async def judge_reply(
    sarvam: Sarvam,
    question: str,
    reply: str,
    planned: datetime,
    today: date,
    said_before: bool = False,
) -> Verdict:
    # Prism does get the question, because "haan" alone means nothing.
    conversation = {"caller_asked": question, "helper_replied": reply}
    answers = await sarvam.decide(conversation, QUESTIONS)
    probabilities = dict(answers["answer"].probabilities)
    contradiction = answers["contradiction"].noul

    maybe = None
    word = maybe_word(reply)
    if word:
        maybe = f"They said “{word}”"
    elif (score := max(answers["holds_back"].noul, answers["maybe"].noul)) >= MAYBE_AT:
        maybe = f"Prism: {score:.0%} chance it's only a maybe"

    heard = None
    label = max(probabilities, key=probabilities.get)
    # A no can have another time in it. A plain "nahi" doesn't need a second request.
    offer_in_a_no = label == "declined" and (
        may_offer(reply) or (not maybe and answers["other_time"].noul >= OTHER_TIME_AT)
    )
    promised = proposed = False
    # Another time that we can read ourselves. For the time we asked for, the models have to agree.
    ours = None if word else promised_time(reply) or proposed_time(reply)
    if ours and closest_time(*ours, "not_stated", planned.time()) == planned.time():
        ours = None
    if not word and (offer_in_a_no or (label == "confirmed" and not maybe) or ours):
        raw = await sarvam.extract("agreed_time", TIME_SYSTEM, f"Reply: {reply}", TIME_SCHEMA)
        heard = keep_what_was_said(raw, reply)
        if heard["hour"] is None and says_yes_to(reply, planned.time()):
            heard |= {"hour": planned.hour, "minute": planned.minute}
        quotes = [
            heard["time_words"] if heard["hour"] is not None else None,
            heard["day_words"] if heard["day"] != "not_stated" else None,
        ]
        quotes = [quote for quote in quotes if quote]
        promised, proposed = promised_at(reply, quotes), proposed_at(reply, quotes)
        if ours:
            heard |= {"hour": ours[0], "minute": ours[1], "period": "not_stated"}
            heard["day"] = "not_stated"
            promised = ours == promised_time(reply)
            proposed = not promised
            # Prism calls "7 vajta chalel?" a maybe. It is, but we ask them again before we book it.
            # Here we know every word, so there is no "if I get the bus" for Prism to have heard.
            if proposed:
                maybe = None
    other_time_score = answers["other_time"].noul
    verdict = decide(
        probabilities,
        contradiction,
        other_time_score,
        heard,
        planned,
        today,
        maybe,
        late=late_word(reply),
        bare=only_yes(reply),
        said_before=said_before,
        comes=says_they_come(reply),
        promised=promised,
        proposed=proposed,
        known=ours is not None,
        waits=waits_for_an_answer(reply),
    )
    if asks_back(reply):
        not_a_question(verdict)
    verdict.asked_not_to_call = answers["no_more_calls"].noul >= NO_MORE_CALLS_AT
    return verdict
