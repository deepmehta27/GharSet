import json
import unicodedata
from datetime import date, datetime, time

import pytest

from app.demo import HOUSE_REQUEST, SAVED_JOBS
from app.household import DEMO_HELPERS
from app.phrases import PHRASES
from app.plan import build_plans, make_plans
from app.sarvam import SarvamError
from app.when import IST, PART_OF_AN_HOUR, SHARP

NOW = datetime(2026, 12, 25, 17, 0, tzinfo=IST)
TEXT = "Kal 4 log dinner pe hain, Sunita ko bol do 6 baje aaye"
DINNER = {
    "who_words": "Sunita ko",
    "helper_name": "Sunita",
    "role": "cook",
    "day_words": "Kal",
    "day": "kal",
    "time_words": "6 baje",
    "hour": 6,
    "minute": None,
    "period": "evening",
    "period_basis": "from_context",
    "occasion": "dinner for guests",
    "people": 4,
    "message": "Dinner is for 4 people.",
}


def plans_for(text, *jobs):
    return build_plans({"jobs": list(jobs)}, text, DEMO_HELPERS, NOW)


def plan_for(text=TEXT, **changes):
    plans = plans_for(text, DINNER | changes)
    assert (len(plans.jobs), plans.notes) == (1, [])
    return plans.jobs[0]


def test_the_main_story():
    plan = plan_for()
    assert (plan.helper.name, plan.helper.language) == ("Sunita", "Marathi")
    assert (plan.day, plan.arrive_at, plan.people) == (date(2026, 12, 26), time(18), 4)
    assert plan.ready
    assert plan.assumptions == ["I took the time as 6 PM."]


NO_NAME = "Kal cook ko 6 baje bulao"


@pytest.mark.parametrize(
    ("text", "changes", "question"),
    [
        (TEXT, {"time_words": None, "hour": None}, "What time should they come?"),
        (TEXT, {"period": "not_stated", "occasion": None}, "Is 6 in the morning or the evening?"),
        (TEXT, {"day": "not_stated"}, "Which day should they come?"),
        (NO_NAME, {"helper_name": None, "role": "not_stated"}, "Who should I call?"),
        (
            "Kal Meena ko 6 baje bulao",
            {"helper_name": "Meena"},
            "Meena is not in your helper list. Who should I call?",
        ),
        (
            "Aaj Sunita ko 4 baje bulao",
            {"day_words": "Aaj", "day": "aaj", "time_words": "4 baje", "hour": 4},
            "That time has already passed. When should they come?",
        ),
    ],
)
def test_it_asks_instead_of_guessing(text, changes, question):
    plan = plan_for(text, **changes)
    assert plan.questions == [question]
    assert not plan.ready


def test_without_a_name_it_picks_the_first_helper_and_says_so():
    plan = plan_for(NO_NAME, helper_name=None)
    assert plan.helper.name == "Sunita"
    assert "I picked Sunita" in plan.assumptions[0]


def test_a_name_in_the_text_counts_even_if_the_model_missed_it():
    assert plan_for(helper_name=None).assumptions == ["I took the time as 6 PM."]


def test_a_made_up_day_or_time_is_asked_about():
    plan = plan_for("Sunita ko dinner ke liye bulao")
    assert plan.questions == ["Which day should they come?", "What time should they come?"]


@pytest.mark.parametrize(
    "message", ["Please come at 6 PM.", "6 baje aana hai", "Dinner is at 18:30.", None]
)
def test_the_message_never_carries_a_clock_time(message):
    """The user can still change the time, and the helper must only hear the approved one."""
    assert plan_for(message=message).message == ""


async def test_the_request_is_sent_once(fake_sarvam):
    jobs = SAVED_JOBS[HOUSE_REQUEST]
    sarvam, client = fake_sarvam(chat=json.dumps({"jobs": jobs}))
    plans = await make_plans(sarvam, HOUSE_REQUEST, DEMO_HELPERS, NOW)
    assert [job.ready for job in plans.jobs] == [True] * 3
    assert len(client.chat_requests) == 1
    assert client.chat_requests[0]["model"] == "sarvam-105b"
    assert sarvam.rupees == pytest.approx(0.0125)


@pytest.mark.parametrize(
    ("occasion", "people", "expected"),
    [
        ("dinner for four", 4, "dinner"),
        ("dinner for 10 guests", 10, "dinner"),
        ("flowers for puja", 4, "flowers for puja"),
        ("dinner for four", None, "dinner for four"),
        (None, 4, None),
    ],
)
def test_the_number_of_people_is_not_said_twice(occasion, people, expected):
    assert plan_for(occasion=occasion, people=people).occasion == expected


SUNITA, LAKSHMI, RAMESH = SAVED_JOBS[HOUSE_REQUEST]


def job(who, words, hour, **changes):
    return (
        DINNER | {"who_words": who, "helper_name": who, "time_words": words, "hour": hour} | changes
    )


def said(plans):
    return [(plan.helper.name, plan.arrive_at.hour) for plan in plans.jobs if plan.helper]


def test_someone_who_is_planned_twice_is_pointed_out():
    """Really happened with "Lakshmi 4 baje" said below a list that had her at 5."""
    text = "Kal Sunita 6 baje. Lakshmi 5 baje. Lakshmi 4 baje"
    jobs = [job("Sunita", "6 baje", 6), job("Lakshmi", "5 baje", 5), job("Lakshmi", "4 baje", 4)]
    plans = plans_for(text, *jobs)
    assert said(plans) == [("Sunita", 18), ("Lakshmi", 17), ("Lakshmi", 16)]
    twice = "I have 2 plans for Lakshmi. If one of them is wrong, don't call for it."
    assert plans.notes == [twice]
    assert plans_for(text, *jobs[:2]).notes == []


def test_one_sentence_for_the_whole_house():
    plans = plans_for(HOUSE_REQUEST, SUNITA, LAKSHMI, RAMESH)
    assert said(plans) == [("Sunita", 18), ("Lakshmi", 16), ("Ramesh", 19)]
    assert [plan.occasion for plan in plans.jobs] == ["dinner", "cleaning", "station drop"]
    assert [plan.people for plan in plans.jobs] == [4, None, None]
    assert {plan.day for plan in plans.jobs} == {date(2026, 12, 26)}
    assert plans.notes == []


def test_nobody_is_added_who_was_not_asked_for():
    """The model once made a job for every helper in the list."""
    empty = {"occasion": None, "people": None, "day_words": None}
    extra = [job(None, None, None, **empty), job("Lakshmi", None, None, **empty)]
    plans = plans_for(TEXT, DINNER, *extra)
    assert said(plans) == [("Sunita", 18)]
    assert plans.notes == []


def test_a_job_we_cannot_place_is_pointed_out():
    text = "Kal Sunita 6 baje dinner banaye, aur 4 baje safai bhi karwani hai"
    plans = plans_for(text, SUNITA, LAKSHMI | {"who_words": None})
    assert said(plans) == [("Sunita", 18)]
    assert plans.notes == ["I may have missed someone. Please check."]


@pytest.mark.parametrize("people", [0, -1, 501])
def test_odd_values_never_block_the_call(people):
    plan = plan_for(people=people, occasion="x" * 70)
    assert (plan.people, len(plan.occasion)) == (None, 60)


def test_if_no_job_quotes_the_request_we_keep_only_one():
    plans = plans_for("6 baje bulao", *[job(name, "6 baje", 6) for name in ("Sunita", "Rekha")])
    assert len(plans.jobs) == 1
    assert plans.notes[0] == "I may have missed someone. Please check."


def test_a_name_without_a_plan_is_pointed_out():
    plans = plans_for(HOUSE_REQUEST, SUNITA, LAKSHMI)
    assert plans.notes == ["You also said Ramesh, but I have no plan for them."]
    plans = plans_for("कल सुनीता 6 बजे आए, रमेश भी", job("सुनीता", "6 बजे", 6, helper_name="Sunita"))
    assert plans.notes == ["You also said Ramesh, but I have no plan for them."]


def test_a_missing_time_is_asked_about_for_that_helper_only():
    text = "Kal Sunita 6 baje aaye, Ramesh station jaaye"
    plans = plans_for(text, SUNITA, RAMESH | {"time_words": "6 pm", "hour": 6})
    assert [plan.questions for plan in plans.jobs] == [[], ["What time should they come?"]]


def test_a_time_said_once_for_two_helpers_is_pointed_out():
    text = "Kal Sunita aur Lakshmi 6 baje aaye, Ramesh 7 baje"
    both = job("Sunita aur Lakshmi", "6 baje", 6)
    jobs = [both | {"helper_name": name} for name in ("Sunita", "Lakshmi")]
    plans = plans_for(text, *jobs, RAMESH)
    assert plans.notes == ["You said 6 PM once, so I used it for Sunita and Lakshmi."]
    # The same words, quoted a little longer, are still said only once.
    jobs[1]["time_words"] = "6 baje aaye"
    assert plans_for(text, *jobs, RAMESH).notes == plans.notes


def test_two_helpers_who_each_have_the_same_time():
    text = "Kal Sunita 6 baje aaye aur Lakshmi bhi 6 baje aaye"
    assert plans_for(text, SUNITA, job("Lakshmi", "6 baje", 6)).notes == []


def test_a_helper_who_is_not_in_the_list_does_not_stop_the_others():
    text = "Kal Sunita 6 baje aaye, Meena 4 baje"
    plans = plans_for(text, SUNITA, job("Meena", "4 baje", 4))
    assert plans.jobs[0].ready
    assert plans.jobs[1].questions == ["Meena is not in your helper list. Who should I call?"]


def test_more_than_four_helpers():
    names = ["Sunita", "Lakshmi", "Meena", "Gita", "Ramesh"]
    text = "Kal " + ", ".join(f"{name} {hour} baje" for hour, name in enumerate(names, 3))
    plans = plans_for(
        text, *[job(name, f"{hour} baje", hour) for hour, name in enumerate(names, 3)]
    )
    assert len(plans.jobs) == 4
    assert plans.notes == [
        "I can plan 4 helpers at a time. Ask me for the others after this.",
        "You also said Ramesh, but I have no plan for them.",
    ]


def test_no_job_at_all_asks_for_everything():
    plans = plans_for("Hello ji")
    assert [plan.questions for plan in plans.jobs] == [
        ["Who should I call?", "Which day should they come?", "What time should they come?"]
    ]


@pytest.mark.parametrize(
    ("text", "words", "minute"),
    [
        ("Kal Sunita 6 baje aaye", "6 baje", 0),
        ("कल सुनीता 6 बजे आए", "6 बजे", 0),
        ("Kal Sunita saadhe 6 baje aaye", "6 baje", 30),
        ("कल सुनीता साढ़े 6 बजे आए", "6 बजे", 30),
        ("Sunita tomorrow at half past 6 PM", "6 PM", 30),
        ("Sunita tomorrow at 6 thirty", "6 thirty", 30),
        ("Kal Sunita 6:30 baje aaye", "6:30 baje", 30),
    ],
)
def test_made_up_minutes_are_dropped(text, words, minute):
    """The model once read "9 बजे" as 9:30."""
    changes = {"day_words": text.split()[0], "time_words": words, "minute": 30}
    changes["day_words"] = "tomorrow" if "tomorrow" in text else changes["day_words"]
    assert plan_for(text, **changes).arrive_at == time(18, minute)


async def test_an_answer_we_cannot_read_is_asked_for_only_once_more(fake_sarvam):
    sarvam, client = fake_sarvam(chat='{"jobs": [')
    with pytest.raises(SarvamError, match="could not read"):
        await make_plans(sarvam, TEXT, DEMO_HELPERS, NOW)
    assert len(client.chat_requests) == 2


@pytest.mark.parametrize(
    "words",
    [
        "शाम 6 बजे",
        "संध्याकाळी 6 वाजता",
        "ಸಂಜೆ 6 ಗಂಟೆಗೆ",
        "சாயங்காலம் 6 மணிக்கு",
        "సాయంత్రం 6 గంటలకు",
        "সন্ধ্যা 6টায়",
        "સાંજે 6 વાગ્યે",
        "വൈകിട്ട് 6 മണിക്ക്",
        "ਸ਼ਾਮ 6 ਵਜੇ",
        "ସନ୍ଧ୍ୟା 6ଟାରେ",
    ],
)
def test_made_up_minutes_are_dropped_in_every_language(words):
    """The model once read "சாயங்காலம் 6 மணிக்கு" as 6:30."""
    at = {"day_words": "Kal", "time_words": words, "minute": 30}
    assert plan_for(f"Kal Sunita {words}", **at).arrive_at == time(18)


@pytest.mark.parametrize(
    ("text", "words"),
    [
        ("সাড়ে 6টায়", "6টায়"),
        ("સાડા 6 વાગ્યે", "6 વાગ્યે"),
        ("ਸਾਢੇ 6 ਵਜੇ", "6 ਵਜੇ"),
        ("ସାଢ଼େ 6ଟାରେ", "6ଟାରେ"),
        ("6ವರೆ ಗಂಟೆಗೆ", "6ವರೆ ಗಂಟೆಗೆ"),
        ("6 அரை மணிக்கு", "6 அரை மணிக்கு"),
        ("6న్నర గంటలకు", "6న్నర గంటలకు"),
        ("6 അര മണിക്ക്", "6 അര മണിക്ക്"),
    ],
)
def test_half_past_is_kept_in_every_language(text, words):
    at = {"day_words": "Kal", "time_words": words, "minute": 30}
    assert plan_for(f"Kal Sunita {text}", **at).arrive_at == time(18, 30)


def test_our_own_words_are_written_like_the_text_we_compare_them_with():
    """Some Bengali, Punjabi and Odia letters can be written in two ways. See _plain."""
    for pattern in (SHARP, PART_OF_AN_HOUR):
        assert unicodedata.is_normalized("NFC", pattern.pattern)


async def test_an_empty_plan_is_asked_for_only_once_more(fake_sarvam):
    """The model once found nobody in a clear request, and got it right the next time."""
    sarvam, client = fake_sarvam(chat='{"jobs": []}')
    plans = await make_plans(sarvam, TEXT, DEMO_HELPERS, NOW)
    assert len(client.chat_requests) == 2
    assert plans.jobs[0].questions == ["Which day should they come?", "What time should they come?"]


@pytest.mark.parametrize("wrong", ["helper_name", "null", None, "Ramesh"])
def test_the_quoted_name_wins(wrong):
    """The model once wrote "helper_name" where the name belongs."""
    plans = plans_for(HOUSE_REQUEST, SUNITA, LAKSHMI | {"helper_name": wrong}, RAMESH)
    assert said(plans) == [("Sunita", 18), ("Lakshmi", 16), ("Ramesh", 19)]


def test_the_word_null_is_nothing():
    plan = plan_for(occasion="null", message="null")
    assert (plan.occasion, plan.message) == (None, "")


def test_a_morning_that_nobody_said_is_asked_about():
    """Really happened: guests were coming, and the cook was sent for at 6 AM."""
    plan = plan_for(period="morning", occasion="guests")
    assert plan.arrive_at is None
    assert plan.questions == ["Is 6 in the morning or the evening?"]


@pytest.mark.parametrize(
    "changes",
    [{"period_basis": "said"}, {"occasion": "breakfast"}, {"occasion": "school tiffin"}],
)
def test_a_morning_that_is_said_or_obvious_is_kept(changes):
    assert plan_for(period="morning", **changes).arrive_at == time(6)


GUESSES = [
    {"period": "morning"},
    {"period": "not_stated", "period_basis": "unknown"},
    {"period": "night"},
]


@pytest.mark.parametrize("guess", GUESSES)
def test_dinner_is_in_the_evening(guess):
    """Really happened: "4 log dinner pe hain, Sunita 6 baje aaye", and we asked if 6 is a morning."""
    plan = plan_for(**guess)
    assert (plan.arrive_at, plan.questions) == (time(18), [])
    # They still see what we made of it before anyone is called.
    assert plan.assumptions == ["I took the time as 6 PM."]


def test_a_dinner_keeps_its_minutes():
    text = "Kal dinner hai, Sunita saadhe 6 baje aaye"
    plan = plan_for(text, time_words="saadhe 6 baje", minute=30, period="morning")
    assert plan.arrive_at == time(18, 30)


@pytest.mark.parametrize(
    "changes",
    [
        {"occasion": "lunch and dinner"},
        {"occasion": "breakfast, lunch and dinner"},
        {"occasion": "school event"},
        {"occasion": None},
    ],
)
def test_only_a_dinner_alone_makes_it_evening(changes):
    plan = plan_for(period="not_stated", period_basis="unknown", **changes)
    assert plan.questions == ["Is 6 in the morning or the evening?"]


@pytest.mark.parametrize(("hour", "asked"), [(1, False), (8, False), (9, True), (12, True)])
def test_a_big_dinner_can_start_early(hour, asked):
    text = f"Kal 4 log dinner pe hain, Sunita ko bol do {hour} baje aaye"
    plan = plan_for(text, time_words=f"{hour} baje", hour=hour, period="morning")
    assert (plan.arrive_at is None) == asked
    assert asked or plan.arrive_at == time(hour + 12)


MAID = {"who_words": "Lakshmi", "helper_name": "Lakshmi", "role": "maid"}
NOBODY = {"who_words": None, "helper_name": None, "role": "not_stated"}


@pytest.mark.parametrize(
    "who",
    [
        MAID,
        # The model sometimes misses the name or the work, or gets the work wrong.
        NOBODY,
        NOBODY | {"role": "maid"},
        NOBODY | {"role": "cook"},
        MAID | {"role": "not_stated"},
        MAID | {"helper_name": None, "role": "cook"},
    ],
)
def test_the_maid_can_clean_in_the_morning_for_a_dinner(who):
    text = "Kal dinner hai, Lakshmi 8 baje safai kare"
    job = who | {"time_words": "8 baje", "hour": 8, "occasion": "cleaning for dinner"}
    plan = plan_for(text, **job, period="morning")
    assert plan.helper.name == "Lakshmi"
    assert plan.questions == ["Is 8 in the morning or the evening?"]


def test_a_maids_job_with_the_cooks_name_is_asked_about():
    plan = plan_for(role="maid", occasion="cleaning for dinner", period="morning")
    assert plan.helper.name == "Sunita"
    assert plan.questions == ["Is 6 in the morning or the evening?"]


def test_without_a_helper_a_dinner_is_not_enough():
    text = "Kal dinner hai, 6 baje kisi ko bulao"
    plan = plan_for(text, **NOBODY, period="morning")
    assert plan.questions == ["Who should I call?", "Is 6 in the morning or the evening?"]


@pytest.mark.parametrize(
    "meal",
    [
        *(
            "lunch",
            "Lunch",
            "breakfast",
            "brunch",
            "nashta",
            "naashte",
            "tiffin",
            "dopahar ka khana",
        ),
        *("लंच", "नाश्ता", "दोपहर का खाना", "दुपारचं जेवण", "ಮಧ್ಯಾಹ್ನದ ಊಟ", "மதிய சாப்பாடு", "మధ్యాహ్న భోజనం"),
        *("দুপুরের খাবার", "બપોરનું જમવાનું", "ഉച്ചയൂണ്", "ਨਾਸ਼ਤਾ", "ମଧ୍ୟାହ୍ନ ଭୋଜନ"),
    ],
)
def test_another_meal_in_the_request_counts_too(meal):
    """The model may only write "dinner", and then 8 can still be the time to start on lunch."""
    text = f"Kal {meal} aur dinner hai, Sunita 8 baje aaye"
    job = {"who_words": "Sunita", "time_words": "8 baje", "hour": 8, "occasion": "dinner"}
    assert plan_for(text, **job, period="morning").questions == [
        "Is 8 in the morning or the evening?"
    ]


MORNINGS = [words.periods[0] for words in PHRASES.values()] + [
    *("Subah", "subha", "savere", "sawere", "sabere", "swere", "tadke", "bhor", "6 am,", "6 a.m."),
    *(
        "सवेरे",
        "तड़के",
        "तड़के".replace("ड़", "\u095c"),
        "भोर",
        "सकाळ",
        "पहाटे",
        "sakal",
        "sakali",
        "pahate",
    ),
    *("ಬೆಳಗ್ಗೆ", "ಮುಂಜಾನೆ", "belagge", "beligge", "காலைல", "kaalai", "పొద్దున", "తెల్లవారుజామున", "podduna"),
    *("ভোরে", "shokale", "સવારના", "વહેલી", "savare", "പുലർച്ചെ", "raavile", "ਤੜਕੇ", "ଭୋରରୁ"),
]


@pytest.mark.parametrize("morning", MORNINGS)
def test_a_morning_that_is_said_is_never_made_an_evening(morning):
    """Also if the model forgets to tell us that it was said, or read it for someone else."""
    text = f"Kal {morning} Sunita 6 baje aaye, dinner ki taiyari karni hai"
    kept = plan_for(text, who_words="Sunita", period="morning", period_basis="said")
    assert kept.arrive_at == time(6)
    asked = plan_for(text, who_words="Sunita", period="morning")
    assert asked.questions == ["Is 6 in the morning or the evening?"]


def test_our_own_samples_have_no_morning_and_no_other_meal():
    """Or the first sentence that people try would get a question."""
    plans = plans_for(HOUSE_REQUEST, DINNER | {"who_words": "Sunita", "period": "morning"})
    assert plans.jobs[0].arrive_at == time(18)
