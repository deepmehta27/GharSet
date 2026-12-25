"""The simulated side of a call: what each made-up helper says if the user doesn't type a reply.

Replies are still judged by the real models. The saved answers below are only used when Sarvam
can't be reached, and they are marked `saved` so the app never shows them as live.
"""

from dataclasses import dataclass
from datetime import date, datetime

from app.household import DEMO_HELPERS
from app.phrases import say_clock
from app.plan import Plan, build_plan
from app.verdict import Verdict, decide

SAMPLE_REQUEST = "Kal 4 log dinner pe hain, Sunita ko bol do 6 baje aaye"


@dataclass(frozen=True)
class ScriptedReply:
    text: str
    meaning: str
    # What Prism answered for this line in a real run on 25 Dec 2026.
    probabilities: dict[str, float]
    contradiction: float
    other_time: float


# What sarvam-105b answered for SAMPLE_REQUEST in a real run on 25 Dec 2026.
SAVED_PLAN = {
    "helper_name": "Sunita",
    "role": "cook",
    "day_words": "Kal",
    "day": "kal",
    "time_words": "6 baje",
    "hour": 6,
    "minute": None,
    "period": "evening",
    "period_basis": "from_context",
    "occasion": "dinner",
    "people": 4,
    "message": "There are four people coming for dinner.",
}

SCRIPT = {
    "h1": ScriptedReply(
        text="नाही हो, मला गावी जायचं आहे. नाही जमणार.",
        meaning="No, I have to go to my village. I won't be able to.",
        probabilities={"confirmed": 0.0103, "declined": 0.9744, "unclear": 0.0153},
        contradiction=0.0359,
        other_time=0.0318,
    ),
    "h2": ScriptedReply(
        text="हां जी, {time} बजे आ जाऊंगी।",
        meaning="Yes, I'll come at {time}.",
        probabilities={"confirmed": 0.9735, "declined": 0.0124, "unclear": 0.0141},
        contradiction=0.0264,
        other_time=0.0229,
    ),
    "h3": ScriptedReply(
        text="ಹೌದು, {time} ಗಂಟೆಗೆ ಬರ್ತೀನಿ.",
        meaning="Yes, I'll come at {time}.",
        probabilities={"confirmed": 0.9727, "declined": 0.0125, "unclear": 0.0148},
        contradiction=0.0267,
        other_time=0.0286,
    ),
    "h4": ScriptedReply(
        text="जी, {time} बजे पहुंच जाऊंगा।",
        meaning="Yes, I'll be there at {time}.",
        probabilities={"confirmed": 0.9751, "declined": 0.0116, "unclear": 0.0133},
        contradiction=0.0250,
        other_time=0.0264,
    ),
}


def scripted_reply(helper_id: str, planned: datetime) -> tuple[str, str]:
    script, clock = SCRIPT[helper_id], say_clock(planned)
    return script.text.format(time=clock), script.meaning.format(time=clock)


def saved_verdict(helper_id: str, planned: datetime, today: date) -> Verdict:
    """The rules still run. Only the model answers are saved ones."""
    script = SCRIPT[helper_id]
    heard = {
        "hour": planned.hour,
        "minute": planned.minute,
        "period": "not_stated",
        "day": "not_stated",
    }
    verdict = decide(
        script.probabilities, script.contradiction, script.other_time, heard, planned, today
    )
    verdict.saved = True
    return verdict


def saved_plan(now: datetime) -> Plan:
    plan = build_plan(SAVED_PLAN, SAMPLE_REQUEST, DEMO_HELPERS, now)
    plan.saved = True
    return plan
