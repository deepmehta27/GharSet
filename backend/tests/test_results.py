"""What the user hears after a call, in their own language."""

import re
from datetime import date, datetime, time
from string import Formatter

import pytest

from app import voice
from app.demo import HOUSE_REQUEST, SAMPLE_REQUEST
from app.household import DEMO_HELPERS, LISTENERS, Language
from app.listener import SCRIPTS, language_heard, language_of
from app.phrases import say_day
from app.results import NAMES, RESULTS, results_of
from app.task import Action, CallResult, Task, act, finish_call, new_task
from app.verdict import Outcome, Verdict
from app.when import IST

NOW = datetime(2026, 12, 25, 18, 0, tzinfo=IST)
SUNITA, REKHA, LAKSHMI, _ = DEMO_HELPERS


def verdict(outcome, **details):
    return Verdict(outcome=outcome, reason="", checks=[], probabilities={}, **details)


def after(answer, helper=SUNITA, helpers=DEMO_HELPERS):
    """A task after one call that ended like this: a verdict, or a call that never got through."""
    task = Task(simulated=True, helper=helper, day=date(2026, 12, 26), arrive_at=time(18))
    task = new_task(task, NOW)
    call = act(task, Action.CALL, task.version, helpers, NOW)
    result, said = (CallResult.CONNECTED, answer) if isinstance(answer, Verdict) else (answer, None)
    finish_call(task, call.id, result, said, helpers, NOW)
    return task


def says(task, language="English", helpers=DEMO_HELPERS):
    return results_of(task, helpers, NOW.date()).get(language)


def test_a_yes():
    task = after(verdict(Outcome.CONFIRMED))
    assert says(task) == "Sunita is confirmed, tomorrow at 6 in the evening."
    assert says(task, "Hindi") == "सुनीता का आना पक्का है, कल शाम 6 बजे।"


def test_a_no_asks_about_the_backup():
    task = after(verdict(Outcome.DECLINED))
    assert says(task) == "Sunita can't come. Should I call Rekha?"
    assert says(task, "Hindi") == "सुनीता का आना नहीं हो पाएगा। क्या मैं रेखा को फोन करूं?"


def test_a_vague_answer_is_told_as_no_clear_yes():
    task = after(verdict(Outcome.UNCLEAR))
    assert says(task) == "Sunita didn't give a clear yes. Should I call once more?"
    expected = "सुनीता ने पक्की हां नहीं कही। क्या मैं उन्हें एक बार फिर फोन करूं?"
    assert says(task, "Hindi") == expected


def test_a_yes_without_a_time_is_put_to_the_user():
    task = after(verdict(Outcome.UNCLEAR, can_accept=True))
    assert says(task) == "Sunita said yes, but didn't say the time. Is that OK?"
    # A bare "haan haan" is still told as no clear yes.
    task = after(verdict(Outcome.UNCLEAR, can_accept=True, shaky=True))
    assert says(task) == "Sunita didn't give a clear yes. Should I call once more?"


def test_a_bare_yes_with_nobody_else_to_call():
    task = after(verdict(Outcome.UNCLEAR, can_accept=True, shaky=True), LAKSHMI)
    call = act(task, Action.CALL_AGAIN, task.version, DEMO_HELPERS, NOW)
    bare = verdict(Outcome.UNCLEAR, can_accept=True, shaky=True)
    finish_call(task, call.id, CallResult.CONNECTED, bare, DEMO_HELPERS, NOW)
    assert task.options[0].action == Action.ACCEPT_YES
    # Both sentences on the screen say the same.
    assert says(task) == "Lakshmi didn't give a clear yes. Is that OK?"
    assert task.headline == "No clear answer from Lakshmi."


@pytest.mark.parametrize("result", [CallResult.NO_ANSWER, CallResult.BUSY, CallResult.FAILED])
def test_a_call_that_never_got_through(result):
    assert says(after(result)) == "I couldn't reach Sunita. Should I call once more?"


def test_another_time_is_only_asked_about_if_it_is_sure():
    offer = {"offered_day": date(2026, 12, 26), "offered_time": time(19, 30)}
    when = "Sunita can come tomorrow at 7:30 in the evening."
    sure = after(verdict(Outcome.COUNTER_OFFER, firm=True, **offer))
    assert says(sure) == f"{when} Is that OK?"
    maybe = after(verdict(Outcome.COUNTER_OFFER, firm=False, **offer))
    assert says(maybe) == f"{when} Should I call once more?"


def test_another_day_without_a_time_has_no_made_up_time():
    offer = verdict(Outcome.COUNTER_OFFER, firm=True, offered_day=date(2026, 12, 28))
    assert says(after(offer)) == "Sunita can come on Monday. Should I call once more?"


@pytest.mark.parametrize(
    ("day", "said"),
    [(24, "on Thursday"), (25, "today"), (27, "the day after tomorrow"), (28, "on Monday")],
)
def test_how_a_day_is_said(day, said):
    assert say_day("English", date(2026, 12, day), date(2026, 12, 25)) == said


def test_an_accepted_offer_is_told_with_the_new_time():
    offer = {"offered_day": date(2026, 12, 26), "offered_time": time(19)}
    task = after(verdict(Outcome.COUNTER_OFFER, firm=True, **offer))
    act(task, Action.ACCEPT_OFFER, task.version, DEMO_HELPERS, NOW)
    assert says(task) == "Sunita is confirmed, tomorrow at 7 in the evening."


def test_no_one_left_to_call():
    assert says(after(verdict(Outcome.DECLINED), LAKSHMI)) == (
        "Lakshmi can't come. There is no one else to call."
    )


def test_they_hear_that_a_helper_wants_no_more_calls():
    task = after(verdict(Outcome.UNCLEAR, asked_not_to_call=True))
    assert says(task) == (
        "Sunita didn't give a clear yes. They asked me not to call again. Should I call Rekha?"
    )


def test_nothing_is_said_during_a_call_or_after_stop():
    task = new_task(
        Task(simulated=True, helper=SUNITA, day=date(2026, 12, 26), arrive_at=time(18)), NOW
    )
    assert results_of(task, DEMO_HELPERS, NOW.date()) == {}
    act(task, Action.CALL, task.version, DEMO_HELPERS, NOW)
    assert results_of(task, DEMO_HELPERS, NOW.date()) == {}
    task = after(verdict(Outcome.DECLINED))
    act(task, Action.CALL_BACKUP, task.version, DEMO_HELPERS, NOW)
    assert results_of(task, DEMO_HELPERS, NOW.date()) == {}
    task = after(verdict(Outcome.DECLINED))
    act(task, Action.STOP, task.version, DEMO_HELPERS, NOW)
    assert results_of(task, DEMO_HELPERS, NOW.date()) == {}


FIELDS = {"confirmed": {"name", "when"}, "offered": {"name", "when"}, "call_backup": {"backup"}}
NAMED = ("declined", "unclear", "no_time", "not_reached")


@pytest.mark.parametrize("language", LISTENERS)
def test_every_sentence_is_complete_in_every_language(language):
    lines = vars(RESULTS[language])
    for field, line in lines.items():
        used = {name for _, name, _, _ in Formatter().parse(line) if name}
        assert used == FIELDS.get(field, {"name"} if field in NAMED else set()), field
        assert line.strip()[-1] in ".।?"
        # A question is only a question if it sounds like one.
        assert line.endswith("?") == (field in ("call_again", "call_backup", "accept")), field
    assert len(set(lines.values())) == len(lines)
    assert set(NAMES[language]) == {helper.id for helper in DEMO_HELPERS}


@pytest.mark.parametrize("language", Language)
def test_every_sentence_is_in_its_own_script(language):
    writes_in = "Hindi" if language == Language.MARATHI else language
    script = next(letters for letters, name in SCRIPTS.items() if name == writes_in)
    for outcome in (Outcome.CONFIRMED, Outcome.DECLINED, Outcome.UNCLEAR):
        text = says(after(verdict(outcome)), language)
        assert re.fullmatch(rf"[{script}\u200c\u200d\s\d:,.।?]+", text), text


def test_results_cover_exactly_what_can_be_spoken():
    assert set(RESULTS) == set(NAMES) == set(LISTENERS)
    assert set(voice.RESULT_CODES) == set(voice.RESULT_VOICES) == set(LISTENERS)


@pytest.mark.parametrize(
    ("text", "language"),
    [
        (SAMPLE_REQUEST, "Hindi"),
        (HOUSE_REQUEST, "Hindi"),
        ("कल सुबह 8 बजे ड्राइवर को बोलो एयरपोर्ट जाना है", "Hindi"),
        ("Sunita को 6 बजे बुलाओ", "Hindi"),
        ("उद्या 4 लोक जेवायला आहेत, सुनीताला 6 वाजता बोलवा", "Marathi"),
        ("Udya Sunita la 6 vajta yayla sanga", "Marathi"),
        ("நாளைக்கு சுனிதாவை 6 மணிக்கு வர சொல்லுங்க", "Tamil"),
        ("Sunita ను రేపు 6 గంటలకు రమ్మనండి", "Telugu"),
        ("ನಾಳೆ 4 ಗಂಟೆಗೆ ಲಕ್ಷ್ಮಿ ಬರಬೇಕು।", "Kannada"),
        ("কাল সুনীতাকে ৬টায় আসতে বলো।", "Bengali"),
        ("કાલે સુનીતાને 6 વાગ્યે બોલાવો", "Gujarati"),
        ("നാളെ 6 മണിക്ക് സുനിത വരണം", "Malayalam"),
        ("ਕੱਲ੍ਹ ਸੁਨੀਤਾ ਨੂੰ 6 ਵਜੇ ਬੁਲਾਓ।", "Punjabi"),
        ("କାଲି ସୁନୀତାଙ୍କୁ 6ଟାରେ ଡାକ।", "Odia"),
        ("Ask Sunita to come at 6 PM tomorrow for dinner", "English"),
        ("?", "English"),
    ],
)
def test_the_language_of_a_typed_request(text, language):
    assert language_of(text) == language


def test_the_language_dictate_heard():
    assert [language_heard(code) for code in voice.CODES.values()] == list(voice.CODES)
    assert (language_heard("or-IN"), language_heard("en-IN")) == ("Odia", "English")
    assert (language_heard("ur-IN"), language_heard(None)) == (None, None)
