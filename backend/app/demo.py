"""The simulated side of a call: what each made-up helper says if the user doesn't type a reply.

Replies are still judged by the real models. The saved answers below are only used when Sarvam
can't be reached, and they are marked `saved` so the app never shows them as live.
"""

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from app.household import DEMO_HELPERS, MEN, Helper, Language
from app.phrases import say_clock
from app.plan import Plans, build_plans
from app.results import results_of
from app.task import Action, CallResult, Task, act, finish_call, new_task
from app.verdict import Verdict, decide
from app.when import IST

SAMPLE_REQUEST = "Kal 4 log dinner pe hain, Sunita ko bol do 6 baje aaye"
HOUSE_REQUEST = (
    "Kal 4 log dinner pe hain. Sunita 6 baje aaye, Lakshmi 4 baje safai kare, "
    "Ramesh 7 baje station jaaye"
)


@dataclass(frozen=True)
class ScriptedReply:
    text: str
    meaning: str
    # What Prism answered for this line in a real run on 25 or 26 Dec 2026. The time was 6 PM, but
    # 4 PM in Kannada and 7 PM for a man in Hindi, like in the house sample.
    probabilities: dict[str, float]
    contradiction: float
    other_time: float


# What sarvam-105b answered in a real run on 26 Dec 2026.
DINNER = {
    "who_words": "Sunita",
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
    "message": "There are four people for dinner.",
}
CLEANING = DINNER | {
    "who_words": "Lakshmi",
    "helper_name": "Lakshmi",
    "role": "maid",
    "time_words": "4 baje",
    "hour": 4,
    "period": "afternoon",
    "occasion": "cleaning",
    "people": None,
    "message": None,
}
STATION = DINNER | {
    "who_words": "Ramesh",
    "helper_name": "Ramesh",
    "role": "driver",
    "time_words": "7 baje",
    "hour": 7,
    "occasion": "station drop",
    "people": None,
    "message": None,
}

# The jobs in each sample request, for when Sarvam can't be reached.
SAVED_JOBS = {SAMPLE_REQUEST: [DINNER], HOUSE_REQUEST: [DINNER, CLEANING, STATION]}

NO = "No, I have to go to my village. I won't be able to."
YES = "Yes, I'll come at {time}."

# What each helper says when nobody plays them. Sunita can't come, everyone else can.
# "yes, a man" is only there where a man says it with other words.
SCRIPT = {
    ("Hindi", "no"): ScriptedReply(
        text="नहीं जी, मुझे गांव जाना है। मैं नहीं आ पाऊंगी।",
        meaning=NO,
        probabilities={"confirmed": 0.0108, "declined": 0.9714, "unclear": 0.0178},
        contradiction=0.0347,
        other_time=0.0480,
    ),
    ("Hindi", "yes"): ScriptedReply(
        text="हां जी, {time} बजे आ जाऊंगी।",
        meaning=YES,
        probabilities={"confirmed": 0.9735, "declined": 0.0124, "unclear": 0.0141},
        contradiction=0.0264,
        other_time=0.0229,
    ),
    ("Hindi", "yes, a man"): ScriptedReply(
        text="जी, {time} बजे पहुंच जाऊंगा।",
        meaning=YES,
        probabilities={"confirmed": 0.9749, "declined": 0.0124, "unclear": 0.0128},
        contradiction=0.0243,
        other_time=0.0270,
    ),
    ("Marathi", "no"): ScriptedReply(
        text="नाही हो, मला गावी जायचं आहे. नाही जमणार.",
        meaning=NO,
        probabilities={"confirmed": 0.0103, "declined": 0.9744, "unclear": 0.0153},
        contradiction=0.0359,
        other_time=0.0318,
    ),
    ("Marathi", "yes"): ScriptedReply(
        text="हो, {time} वाजता नक्की येते.",
        meaning=YES,
        probabilities={"confirmed": 0.9750, "declined": 0.0119, "unclear": 0.0131},
        contradiction=0.0254,
        other_time=0.0213,
    ),
    ("Marathi", "yes, a man"): ScriptedReply(
        text="हो, {time} वाजता नक्की येतो.",
        meaning=YES,
        probabilities={"confirmed": 0.9764, "declined": 0.0109, "unclear": 0.0127},
        contradiction=0.0259,
        other_time=0.0208,
    ),
    ("Kannada", "no"): ScriptedReply(
        text="ಇಲ್ಲ, ನಾನು ಊರಿಗೆ ಹೋಗಬೇಕು. ಬರೋಕೆ ಆಗಲ್ಲ.",
        meaning=NO,
        probabilities={"confirmed": 0.0094, "declined": 0.9786, "unclear": 0.0120},
        contradiction=0.0306,
        other_time=0.0331,
    ),
    ("Kannada", "yes"): ScriptedReply(
        text="ಹೌದು, {time} ಗಂಟೆಗೆ ಬರ್ತೀನಿ.",
        meaning=YES,
        probabilities={"confirmed": 0.9766, "declined": 0.0109, "unclear": 0.0124},
        contradiction=0.0265,
        other_time=0.0273,
    ),
    ("Tamil", "no"): ScriptedReply(
        text="இல்லைங்க, நான் ஊருக்கு போகணும். என்னால வர முடியாது.",
        meaning=NO,
        probabilities={"confirmed": 0.0099, "declined": 0.9778, "unclear": 0.0122},
        contradiction=0.0296,
        other_time=0.0290,
    ),
    ("Tamil", "yes"): ScriptedReply(
        text="சரிங்க, {time} மணிக்கு கண்டிப்பா வந்துடுறேன்.",
        meaning=YES,
        probabilities={"confirmed": 0.9771, "declined": 0.0112, "unclear": 0.0117},
        contradiction=0.0270,
        other_time=0.0244,
    ),
    ("Telugu", "no"): ScriptedReply(
        text="లేదండీ, నేను ఊరికి వెళ్ళాలి. రాలేను.",
        meaning=NO,
        probabilities={"confirmed": 0.0088, "declined": 0.9783, "unclear": 0.0129},
        contradiction=0.0279,
        other_time=0.0341,
    ),
    ("Telugu", "yes"): ScriptedReply(
        text="సరే అండీ, {time} గంటలకు తప్పకుండా వస్తాను.",
        meaning=YES,
        probabilities={"confirmed": 0.9775, "declined": 0.0112, "unclear": 0.0114},
        contradiction=0.0265,
        other_time=0.0225,
    ),
    ("Bengali", "no"): ScriptedReply(
        text="না, আমাকে গ্রামে যেতে হবে। আসতে পারব না।",
        meaning=NO,
        probabilities={"confirmed": 0.0108, "declined": 0.9681, "unclear": 0.0210},
        contradiction=0.0360,
        other_time=0.0409,
    ),
    ("Bengali", "yes"): ScriptedReply(
        text="হ্যাঁ, {time}টায় চলে আসব।",
        meaning=YES,
        probabilities={"confirmed": 0.9727, "declined": 0.0129, "unclear": 0.0144},
        contradiction=0.0256,
        other_time=0.0257,
    ),
    ("Gujarati", "no"): ScriptedReply(
        text="ના, મારે ગામ જવાનું છે. નહીં આવી શકું.",
        meaning=NO,
        probabilities={"confirmed": 0.0131, "declined": 0.9673, "unclear": 0.0195},
        contradiction=0.0326,
        other_time=0.0281,
    ),
    ("Gujarati", "yes"): ScriptedReply(
        text="હા, {time} વાગ્યે આવી જઈશ.",
        meaning=YES,
        probabilities={"confirmed": 0.9717, "declined": 0.0135, "unclear": 0.0148},
        contradiction=0.0270,
        other_time=0.0255,
    ),
    ("Malayalam", "no"): ScriptedReply(
        text="ഇല്ല, എനിക്ക് നാട്ടിൽ പോകണം. വരാൻ പറ്റില്ല.",
        meaning=NO,
        probabilities={"confirmed": 0.0107, "declined": 0.9743, "unclear": 0.0151},
        contradiction=0.0301,
        other_time=0.0298,
    ),
    ("Malayalam", "yes"): ScriptedReply(
        text="ശരി, {time} മണിക്ക് ഞാൻ എത്തിക്കോളാം.",
        meaning=YES,
        probabilities={"confirmed": 0.9732, "declined": 0.0128, "unclear": 0.0141},
        contradiction=0.0269,
        other_time=0.0254,
    ),
    ("Punjabi", "no"): ScriptedReply(
        text="ਨਹੀਂ ਜੀ, ਮੈਂ ਪਿੰਡ ਜਾਣਾ ਹੈ। ਮੈਥੋਂ ਨਹੀਂ ਆਇਆ ਜਾਣਾ।",
        meaning=NO,
        probabilities={"confirmed": 0.0106, "declined": 0.9679, "unclear": 0.0215},
        contradiction=0.0337,
        other_time=0.0371,
    ),
    ("Punjabi", "yes"): ScriptedReply(
        text="ਹਾਂ ਜੀ, {time} ਵਜੇ ਆ ਜਾਵਾਂਗੀ।",
        meaning=YES,
        probabilities={"confirmed": 0.9774, "declined": 0.0107, "unclear": 0.0119},
        contradiction=0.0239,
        other_time=0.0205,
    ),
    ("Punjabi", "yes, a man"): ScriptedReply(
        text="ਹਾਂ ਜੀ, {time} ਵਜੇ ਆ ਜਾਵਾਂਗਾ।",
        meaning=YES,
        probabilities={"confirmed": 0.9750, "declined": 0.0122, "unclear": 0.0128},
        contradiction=0.0255,
        other_time=0.0239,
    ),
    ("Odia", "no"): ScriptedReply(
        text="ନା, ମୋତେ ଗାଁକୁ ଯିବାର ଅଛି। ଆସିପାରିବି ନାହିଁ।",
        meaning=NO,
        probabilities={"confirmed": 0.0102, "declined": 0.9735, "unclear": 0.0163},
        contradiction=0.0317,
        other_time=0.0310,
    ),
    ("Odia", "yes"): ScriptedReply(
        text="ହଁ, {time}ଟାରେ ଆସିଯିବି।",
        meaning=YES,
        probabilities={"confirmed": 0.9734, "declined": 0.0122, "unclear": 0.0144},
        contradiction=0.0249,
        other_time=0.0227,
    ),
}


def sample_calls() -> list[tuple[Helper, time]]:
    """Every call in the sample stories. Their voices are saved, so they can be heard without a
    key. Sunita's is saved in every language, because the user can pick another one."""
    sunita, rekha, lakshmi, ramesh = DEMO_HELPERS
    in_every_language = [sunita.model_copy(update={"language": name}) for name in Language]
    return [(helper, time(18)) for helper in [*in_every_language, rekha]] + [
        (lakshmi, time(CLEANING["hour"] + 12)),
        (ramesh, time(STATION["hour"] + 12)),
    ]


def sample_results(today: date) -> set[str]:
    """What the user hears after those calls, and after a vague answer from Sunita. Only in Hindi,
    because that is what the sample requests are written in."""
    now, said = datetime.combine(today, time(9), IST), set()
    vague = decide({"confirmed": 0, "declined": 0, "unclear": 1}, 0, 0, None, now, today)
    for helper, clock in sample_calls():
        for verdict in (None, vague) if helper.id == "h1" else (None,):
            task = Task(
                simulated=True, helper=helper, day=today + timedelta(days=1), arrive_at=clock
            )
            call = act(new_task(task, now), Action.CALL, task.version, DEMO_HELPERS, now)
            verdict = verdict or saved_verdict(helper, task.planned_for, today)
            finish_call(task, call.id, CallResult.CONNECTED, verdict, DEMO_HELPERS, now)
            said.add(results_of(task, DEMO_HELPERS, today)[Language.HINDI])
    return said


def script_for(helper: Helper) -> ScriptedReply:
    if helper.id == "h1":
        return SCRIPT[helper.language, "no"]
    yes = SCRIPT[helper.language, "yes"]
    return SCRIPT.get((helper.language, "yes, a man"), yes) if helper.id in MEN else yes


def scripted_reply(helper: Helper, planned: datetime) -> tuple[str, str]:
    script, clock = script_for(helper), say_clock(planned)
    return script.text.format(time=clock), script.meaning.format(time=clock)


HINDI = {
    NO: "नहीं, मुझे गांव जाना है। आना नहीं हो पाएगा।",
    YES: "हां, {time} बजे आना हो जाएगा।",
}


def scripted_meaning_hi(helper: Helper, planned: datetime) -> str:
    return HINDI[script_for(helper).meaning].format(time=say_clock(planned).split()[0])


def saved_verdict(helper: Helper, planned: datetime, today: date) -> Verdict:
    """The rules still run. Only the model answers are saved ones."""
    script = script_for(helper)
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


def saved_plans(text: str, now: datetime) -> Plans | None:
    """Only the sample requests have one."""
    request = text.strip(" .\n")
    if request not in SAVED_JOBS:
        return None
    plans = build_plans({"jobs": SAVED_JOBS[request]}, request, DEMO_HELPERS, now)
    for job in plans.jobs:
        job.saved = True
    return plans
