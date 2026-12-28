import json
from datetime import date, datetime, time, timedelta
from pathlib import Path

import pytest

from app.demo import SCRIPT
from app.maybe import late_word, maybe_word
from app.meanings import (
    may_offer,
    only_yes,
    promised_at,
    proposed_at,
    proposed_time,
    says_they_come,
    says_yes_to,
    waits_for_an_answer,
)
from app.verdict import decide, judge_reply, not_a_question

TODAY = date(2026, 12, 25)
SIX_PM = datetime(2026, 12, 26, 18)
YES = {"confirmed": 0.95, "declined": 0.02, "unclear": 0.03}
NO = {"confirmed": 0.05, "declined": 0.90, "unclear": 0.05}
VAGUE = {"confirmed": 0.20, "declined": 0.10, "unclear": 0.70}
FAIRLY_SURE = {"confirmed": 0.77, "declined": 0.21, "unclear": 0.02}


def heard(hour=6, period="not_stated", day="not_stated"):
    return {"hour": hour, "minute": None, "period": period, "day": day}


@pytest.mark.parametrize(
    ("probabilities", "contradiction", "time_heard", "outcome"),
    [
        (YES, 0.1, heard(), "confirmed"),
        (NO, 0.1, None, "declined"),
        (VAGUE, 0.1, None, "unclear"),
        # Each check on its own must be able to stop a "confirmed".
        ({"confirmed": 0.84, "declined": 0.06, "unclear": 0.10}, 0.1, heard(), "unclear"),
        (YES, 0.7, heard(), "unclear"),
        (YES, 0.1, heard(hour=None), "unclear"),
        (YES, 0.1, None, "unclear"),
        (YES, 0.1, heard(hour=7), "counter_offer"),
        (YES, 0.1, heard(period="morning"), "counter_offer"),
        (YES, 0.1, heard(day="kal"), "confirmed"),
        (YES, 0.1, heard(day="parso"), "counter_offer"),
        (YES, 0.1, heard(hour=None, day="parso"), "counter_offer"),
        # A fairly sure yes to another day or time is passed on. It never becomes "confirmed".
        (FAIRLY_SURE, 0.1, heard(day="parso"), "counter_offer"),
        (FAIRLY_SURE, 0.1, heard(hour=7), "counter_offer"),
        (FAIRLY_SURE, 0.1, heard(), "unclear"),
        (FAIRLY_SURE, 0.1, heard(hour=None), "unclear"),
        ({"confirmed": 0.50, "declined": 0.25, "unclear": 0.25}, 0.1, heard(hour=7), "unclear"),
        # A weak "no" is not a no.
        ({"confirmed": 0.25, "declined": 0.50, "unclear": 0.25}, 0.1, None, "unclear"),
    ],
)
def test_rules(probabilities, contradiction, time_heard, outcome):
    # Here Prism agrees with sarvam-105b about the time. The test below covers the rest.
    other_time = 0.9 if outcome == "counter_offer" else 0.1
    verdict = decide(probabilities, contradiction, other_time, time_heard, SIX_PM, TODAY)
    assert verdict.outcome == outcome


def test_a_yes_to_the_time_they_offered_themselves_is_a_yes():
    """First "6 nahi, 7 vajta yete", and in the next call "हा, मला जमेल" to 7."""
    no_time = heard(hour=None)
    verdict = decide(YES, 0.1, 0.1, no_time, SIX_PM, TODAY, said_before=True, comes=True)
    assert verdict.outcome == "confirmed"
    assert all(check.passed for check in verdict.checks)
    assert verdict.checks[-1].detail == "They offered 6 PM in the call before"


@pytest.mark.parametrize(
    ("probabilities", "contradiction", "changes"),
    [
        (YES, 0.1, {"bare": True}),
        # "Haan, sun rahi hoon" is more than a bare yes, and still says nothing about coming.
        (YES, 0.1, {"comes": False}),
        (YES, 0.1, {"maybe": "They said “dekhti hoon”"}),
        (YES, 0.7, {}),
        (FAIRLY_SURE, 0.1, {}),
        (NO, 0.1, {}),
    ],
)
def test_having_offered_it_before_replaces_no_other_check(probabilities, contradiction, changes):
    changes = {"said_before": True, "comes": True} | changes
    verdict = decide(probabilities, contradiction, 0.1, None, SIX_PM, TODAY, **changes)
    assert verdict.outcome != "confirmed"
    # Only a clear yes can be accepted by the user, never a maybe or two different things.
    assert verdict.can_accept == (bool(changes.get("bare")) or not changes["comes"])


@pytest.mark.parametrize("said_before", [True, False])
@pytest.mark.parametrize("hour", [None, 6])
@pytest.mark.parametrize("other_time", [0.1, 0.9])
def test_a_yes_that_may_be_late_is_never_confirmed_by_itself(said_before, hour, other_time):
    """Not even with the time in it: "6 baje aaungi, thoda late hoga"."""
    verdict = decide(
        *(YES, 0.1, other_time, heard(hour=hour), SIX_PM, TODAY),
        late="late",
        said_before=said_before,
    )
    assert (verdict.outcome, verdict.can_accept, verdict.shaky) == ("unclear", True, True)
    assert verdict.reason == "They said yes, but they may be late."
    assert verdict.checks[-1].detail == "They said “late”"


# What Prism said about "6 nahi, 7 baje" in Hindi and in Kannada. The no is only to 6.
IN_HINDI = {"confirmed": 0.94, "declined": 0.03, "unclear": 0.03}
IN_KANNADA = {"confirmed": 0.62, "declined": 0.35, "unclear": 0.03}


@pytest.mark.parametrize(
    ("probabilities", "contradiction", "late", "settled"),
    [
        (IN_HINDI, 0.03, None, True),
        (IN_KANNADA, 0.03, None, True),
        ({"confirmed": 0.62, "declined": 0.23, "unclear": 0.15}, 0.03, None, True),
        ({"confirmed": 0.62, "declined": 0.22, "unclear": 0.16}, 0.03, None, False),
        ({"confirmed": 0.80, "declined": 0.02, "unclear": 0.18}, 0.03, None, False),
        # "7 baje aaungi, thoda late hoga": the user would book 7 and never hear about the "late".
        (IN_HINDI, 0.03, "late", False),
    ],
)
def test_another_time_is_settled_if_only_the_old_time_got_a_no(
    probabilities, contradiction, late, settled
):
    verdict = decide(probabilities, contradiction, 0.9, heard(hour=7), SIX_PM, TODAY, late=late)
    assert (verdict.outcome, verdict.settled) == ("counter_offer", settled)
    clear = next(check for check in verdict.checks if check.name == "Clear yes")
    assert clear.passed == (settled or probabilities is IN_HINDI)
    if probabilities is IN_KANNADA:
        assert clear.detail == "Prism: 3% chance it's unclear"


def test_the_time_we_asked_for_still_needs_a_clear_yes():
    verdict = decide(IN_KANNADA, 0.03, 0.1, heard(), SIX_PM, TODAY)
    assert (verdict.outcome, verdict.settled, verdict.can_accept) == ("unclear", False, False)


def test_late_does_not_hide_another_time():
    """ "8 baje aaungi, thoda late hoga" is an offer for 8."""
    verdict = decide(YES, 0.1, 0.9, heard(hour=8), SIX_PM, TODAY, late="late")
    assert verdict.outcome == "counter_offer"


LATE = """
Haan aa jaungi, thoda late hoga | हां आ जाऊंगी, थोड़ी देर होगी | Haan, der se aaungi
हां, थोड़ा लेट हो जाएगा | हो येते, थोडा उशीर होईल | Ho yete, thoda ushir hoil | उशिरा येईन
ಬರ್ತೀನಿ, ಸ್ವಲ್ಪ ತಡ ಆಗುತ್ತೆ | ಸ್ವಲ್ಪ ಲೇಟಾಗುತ್ತೆ | Bartini, swalpa tada aagutte
வரேன், கொஞ்சம் லேட் ஆகும் | கொஞ்சம் தாமதமா வரேன் | Varen, konjam neram aagum
వస్తాను, కొంచెం ఆలస్యం అవుతుంది | కొంచెం లేట్ అవుతుంది | Vastanu, konchem aalasyam
আসব, একটু দেরি হবে | Asbo, ektu deri hobe | આવીશ, થોડું મોડું થશે | Aavish, thodu modu thashe
വരാം, കുറച്ച് വൈകും | Varam, kurach vaikum | ਆਵਾਂਗੀ, ਥੋੜ੍ਹੀ ਦੇਰ ਹੋਵੇਗੀ | ଆସିବି, ଟିକେ ଡେରି ହେବ
Yes, but I'll be a bit late | थोड़ा टाइम लगेगा | थोडा वेळ लागेल
"""


@pytest.mark.parametrize("reply", LATE.strip().replace("\n", " | ").split(" | "))
def test_we_know_late_in_every_language(reply):
    assert late_word(reply)


@pytest.mark.parametrize(
    "reply",
    ["हा, मला जमेल.", "Haan, 6 baje aa jaungi", "Plate laga dungi, 6 baje", "Under aa jaungi"]
    + ["Ho, nakki yete", "வரேன், 6 மணிக்கு", "Haan, model wali gali se aaungi"],
)
def test_a_reply_without_late(reply):
    assert late_word(reply) is None


EVENING = """
हां, शाम 7 बजे | Haan, sham 7 baje | हो, संध्याकाळी 7 ला | Ho, sandhyakali 7 la | ಸಂಜೆ 7 ಗಂಟೆಗೆ | Sanje 7 gantege
மாலை 7 மணிக்கு | சாயங்காலம் 7 மணிக்கு | Maalai 7 manikku | సాయంత్రం 7 గంటలకు | Saayantram 7 gantalaku
সন্ধ্যা 7টায় | বিকেল 5টায় | Shondha 7tay | સાંજે 7 વાગ્યે | Saanje 7 vagye | ਸ਼ਾਮ 7 ਵਜੇ | ସନ୍ଧ୍ୟା 7ଟାରେ
വൈകുന്നേരം 7 മണിക്ക് വരാം | വൈകിട്ട് 7 മണിക്ക് | വൈകീട്ട് 7ന് | Vaikunneram 7 manikku | Vaikittu 7 manikku
"""


@pytest.mark.parametrize("reply", EVENING.strip().replace("\n", " | ").split(" | "))
def test_evening_is_not_late_in_any_language(reply):
    assert late_word(reply) is None


@pytest.mark.parametrize(
    ("reply", "word"),
    [
        ("വൈകുന്നേരം 7 മണിക്ക് വരാം, കുറച്ച് വൈകും", "വൈകും"),
        ("വൈകിട്ട് 7, വൈകി വരാം", "വൈകി"),
        ("Vaikunneram 7 manikku, kurach vaikum", "vaikum"),
        ("Vaikittu 7, vaiki varam", "vaiki"),
    ],
)
def test_late_in_the_evening_is_still_late(reply, word):
    assert late_word(reply) == word


def test_the_word_is_shown_as_they_said_it():
    assert late_word("ಸ್ವಲ್ಪ ಲೇಟಾಗುತ್ತೆ") == "ಲೇಟಾಗುತ್ತೆ"


def test_having_offered_it_before_does_not_hide_a_new_time():
    verdict = decide(YES, 0.1, 0.9, heard(hour=8), SIX_PM, TODAY, said_before=True)
    assert verdict.outcome == "counter_offer"
    # Prism heard another time, but we couldn't read which one.
    verdict = decide(YES, 0.1, 0.9, heard(hour=None), SIX_PM, TODAY, said_before=True)
    assert (verdict.outcome, verdict.can_accept) == ("unclear", False)


@pytest.mark.parametrize(
    "reply",
    ["Haan haan", "हो हो", "Ho", "ಹೂಂ ಹೂಂ", "சரி சரி", "हा, हा.", "Haan ji, theek hai", "OK"]
    + ["Haanji", "हांजी", "होय", "अच्छा ठीक है", "ಸರಿ", "Haan didi", "ஆமா", "అవును", "ঠিক আছে"]
    + ["હા, સારું", "അതെ", "ਹਾਂਜੀ, ਠੀਕ ਹੈ", "ହଉ, ଠିକ ଅଛି"]
    # How people pick up a phone.
    + ["Hello? Haan haan.", "हेलो? हाँ हाँ।", "Hello. Haan ji, boliye.", "हैलो, हां बोलिए", "Hello?"]
    + ["ಹಲೋ? ಹೂಂ ಹೂಂ.", "ஹலோ? சரி சரி.", "హలో, అవును", "হ্যালো? হ্যাঁ", "હેલો, હા હા", "ഹലോ, അതെ"]
    + ["ਹੈਲੋ? ਹਾਂਜੀ", "ହେଲୋ, ହଁ", "Namaste. Haan haan, kaun?"],
)
def test_a_bare_yes(reply):
    assert only_yes(reply)


@pytest.mark.parametrize("reply", ["हा, मला जमेल.", "Haan, aa jaungi", "ಹೌದು, ಬರ್ತೀನಿ", "சரி, வரேன்"])
def test_more_than_a_bare_yes(reply):
    assert not only_yes(reply)
    assert says_they_come(reply)


@pytest.mark.parametrize(
    "reply",
    ["Hello? Haan, aa jaungi.", "हाँ, मैं आ जाऊँगी।", "Haan, pakka", "Yes, I will come", "Ho, chalel"]
    + ["ಖಂಡಿತ ಬರ್ತೀನಿ", "సరే, వస్తాను", "হ্যাঁ, আসব", "હા, આવીશ", "ശരി, വരാം", "ਹਾਂ, ਆਵਾਂਗੀ", "ହଁ, ଆସିବି"],
)
def test_words_that_say_they_come(reply):
    assert says_they_come(reply)


@pytest.mark.parametrize(
    "reply",
    ["Hello? Haan haan.", "Haan, sun rahi hoon", "Haan, Sunita bol rahi hoon", "Haan, nahi aaungi"]
    + ["Haan, pakka nahi", "Theek hai, baad mein baat karte hain"],
)
def test_words_that_dont(reply):
    assert not says_they_come(reply)


@pytest.mark.parametrize(
    ("reply", "outcome"),
    [
        ("Haan haan", "unclear"),
        ("Hello? Haan haan.", "unclear"),
        ("Hello. Haan ji, boliye.", "unclear"),
        ("Hello? Haan, sun rahi hoon.", "unclear"),
        ("Hello? Haan, aa jaungi.", "confirmed"),
    ],
)
async def test_picking_up_is_no_yes_to_their_own_offer(fake_sarvam, reply, outcome):
    """Prism is sure about each of them, and the time was their own idea in the call before."""
    sarvam, _ = fake_sarvam(chat=read(None, None), answer=YES)
    verdict = await judge_reply(sarvam, "Kal 6 baje?", reply, SIX_PM, TODAY, said_before=True)
    assert verdict.outcome == outcome


@pytest.mark.parametrize(
    ("time_heard", "other_time"),
    [(heard(), 0.9), (heard(hour=7), 0.1), (heard(hour=None, day="parso"), 0.1)],
)
def test_unclear_when_the_two_models_heard_different_times(time_heard, other_time):
    verdict = decide(YES, 0.1, other_time, time_heard, SIX_PM, TODAY)
    assert verdict.outcome == "unclear"
    assert verdict.reason == "I'm not sure which time they meant."


def test_confirmed_means_every_check_passed():
    verdict = decide(YES, 0.1, 0.1, heard(), SIX_PM, TODAY)
    assert [c.name for c in verdict.checks] == [
        "Clear yes",
        "No contradiction",
        "Same day and time",
    ]
    assert all(c.passed for c in verdict.checks)


def test_a_different_time_is_kept_so_we_can_ask_about_it():
    verdict = decide(YES, 0.1, 0.9, heard(hour=7), SIX_PM, TODAY)
    assert verdict.offered_time == time(19)
    assert verdict.reason == "They can come, but at 7 PM."


def read(time_words="6 vajta", hour=6, **changes):
    """What sarvam-105b sends back, with the words it says it read."""
    raw = heard(hour=hour) | {"time_words": time_words, "period_words": None, "day_words": None}
    return json.dumps(raw | changes)


async def test_prism_gets_the_question_with_the_reply(fake_sarvam):
    sarvam, client = fake_sarvam(chat=read(), answer=YES)
    await judge_reply(sarvam, "Kal 6 baje?", "Ho, 6 vajta yete", SIX_PM, TODAY)
    state = client.decision_requests[0]["state"]
    assert state == {"caller_asked": "Kal 6 baje?", "helper_replied": "Ho, 6 vajta yete"}


async def test_no_second_request_when_the_answer_is_not_a_yes(fake_sarvam):
    sarvam, client = fake_sarvam(answer=NO)
    await judge_reply(sarvam, "Kal 6 baje?", "Nahi", SIX_PM, TODAY)
    assert client.chat_requests == []


async def test_the_time_reader_never_sees_the_callers_time(fake_sarvam):
    """It once copied "6 baje" from the question into a bare "haan haan"."""
    sarvam, client = fake_sarvam(chat=read(None, None), answer=YES)
    verdict = await judge_reply(sarvam, "Kal 6 baje aa paoge?", "Haan haan", SIX_PM, TODAY)
    assert "Kal 6 baje" not in json.dumps(client.chat_requests[0]["messages"])
    assert verdict.outcome == "unclear"


async def test_a_time_the_helper_never_said_is_thrown_away(fake_sarvam):
    sarvam, _ = fake_sarvam(chat=read("6 baje"), answer=YES)
    verdict = await judge_reply(sarvam, "Kal 6 baje?", "Haan haan", SIX_PM, TODAY)
    assert (verdict.outcome, verdict.reason) == (
        "unclear",
        "They said yes, but didn't repeat the time.",
    )


async def test_we_notice_when_they_want_no_more_calls(fake_sarvam):
    sarvam, _ = fake_sarvam(answer=NO, no_more_calls=0.9)
    verdict = await judge_reply(sarvam, "Kal 6 baje?", "Phone mat karna", SIX_PM, TODAY)
    assert verdict.asked_not_to_call


# Prism said "confirmed" to every one of these, with 85% to 97%.
SEE_AT_SIX = [
    "சரி, 6 மணிக்கு பார்க்கலாம்",
    "Seri, 6 mani ku paakalam",
    "సరే, 6 గంటలకు చూద్దాం",
    "আচ্ছা, 6টায় দেখি",
    "હા, 6 વાગ્યે જોઈશ",
    "Ha, 6 vagye joishu",
    "ശരി, 6 മണിക്ക് നോക്കാം",
    "6 മണിക്ക് വരുമായിരിക്കും",
    "ਹਾਂ, 6 ਵਜੇ ਦੇਖਦੇ ਹਾਂ",
    "ହଁ, 6ଟାରେ ଦେଖିବି",
    "ಹೂಂ, 6 ಗಂಟೆಗೆ ನೋಡೋಣ",
    "Hoon, 6 gantege nodona",
    "Haan, 6 baje DEKHTI hoon!",
    "हो, 6 वाजता (बघते)",
    # Nobody types neatly, and some try to fool it.
    "Haan,dekhti hoon 6 baje",
    "Haan.dekhti hoon 6 baje",
    "haan/dekhti/6baje",
    "6baje,dekhte hain",
    "haandekhti hoon 6 baje",
    "Haan\u200b dekh\u200dti hoon, 6 baje",
    "ठीक है,देखती हूं 6 बजे",
    "6 baje dekh lungi",
    "6 बजे देख लूंगी",
    "Dekha jayega, 6 baje",
    "Ho, 6 vajta bagte",
    "Sare, 6 gantalaku chusthanu",
    "Seri, 6 maniku pakalam",
    "6 மணிக்கு பாப்போம்",
    "Ha, 6 vagye joiye",
    "6 વાગ્યે જોઈ લઈશ",
    "Sari, 6 maniku nokam",
    "ହଁ, 6ଟାରେ ଦେଖାଯାଉ",
    "আচ্ছা, 6টায় দেখা যাক",
    "Ok, let me see, 6 o'clock",
    "Ok, let’s see at 6",
    "We'll see, 6 maybe",
    "I will see. 6 pm",
]


@pytest.mark.parametrize("reply", SEE_AT_SIX)
async def test_i_will_see_at_six_is_never_a_yes(fake_sarvam, reply):
    sarvam, client = fake_sarvam(answer=YES, chat=read(time_words="6"))
    verdict = await judge_reply(sarvam, "6 baje?", reply, SIX_PM, TODAY)
    assert (verdict.outcome, verdict.firm) == ("unclear", False)
    clear_yes = verdict.checks[0]
    assert (clear_yes.passed, clear_yes.detail) == (False, f"They said “{maybe_word(reply)}”")
    assert client.chat_requests == []


@pytest.mark.parametrize(
    ("reply", "word"),
    [
        ("Haan,DEKHTI hoon 6 baje", "dekhti"),
        ("Ok, let’s see at 6", "let's see"),
        ("Hmm. I'll see", "i'll see"),
        ("6 மணிக்கு 'பார்க்கலாம்'!", "பார்க்கலாம்"),
        ("6 baje dekh lungi", "dekh lungi"),
    ],
)
def test_the_screen_shows_the_whole_word(reply, word):
    assert maybe_word(reply) == word


@pytest.mark.parametrize("question", ["holds_back", "maybe"])
async def test_a_condition_is_never_a_yes(fake_sarvam, question):
    sarvam, _ = fake_sarvam(answer=YES, chat=read(), **{question: 0.6})
    verdict = await judge_reply(sarvam, "6 baje?", "6 vajta jamla tar yete", SIX_PM, TODAY)
    assert verdict.outcome == "unclear"
    assert verdict.checks[0].detail == "Prism: 60% chance it's only a maybe"


async def test_a_no_with_i_will_see_in_it_is_still_a_no(fake_sarvam):
    sarvam, _ = fake_sarvam(answer=NO)
    verdict = await judge_reply(sarvam, "6 baje?", "Nahi, dekhti hoon toh time nahi", SIX_PM, TODAY)
    assert verdict.outcome == "declined"
    assert verdict.checks[0].detail == "Prism: 90% declined"


@pytest.mark.parametrize(
    "reply",
    [
        "Haan ji, 6 baje",
        "Bachchon ko dekhkar 6 baje aa jaungi",
        "पाहुणे येतात, 6 वाजता येते",
        "சரிங்க, 6 மணிக்கு கண்டிப்பா வந்துடுறேன்.",
        "ശരി, 6 മണിക്ക് ഞാൻ എത്തിക്കോളാം.",
        # "See you at 6" is a yes.
        "কাল 6টায় দেখা হবে",
        "Ok, I'll see you at 6",
    ],
)
def test_a_real_yes_has_no_maybe_in_it(reply):
    assert maybe_word(reply) is None


@pytest.mark.parametrize(
    ("fine", "still_a_maybe"),
    [
        ("சரி, பாப்பாவ தூங்க வச்சுட்டு 6 மணிக்கு வரேன்", "சரி, பாப்பா தூங்கட்டும், பாப்போம்"),
        ("കുട്ടിയെ നോക്കാൻ 6 മണിക്ക് വരാം", "കുട്ടിയെ നോക്കാൻ വരാം, നോക്കാം"),
        ("Kuttiye nokkan 6 manikku varam", "Nokkam, 6 manikku"),
        ("Haan, khana main dekh lungi, 6 baje aaungi", "Khana dekh lungi, baaki dekhte hain"),
        ("हां, खाना मैं देख लूंगी, 6 बजे आऊंगी", "हां, मैं देख लूंगी"),
        ("Ji dekhiye, main 6 baje aa jaungi", "Ji dekhiye, dekhti hoon"),
    ],
)
def test_words_that_only_look_like_a_maybe(fine, still_a_maybe):
    assert maybe_word(fine) is None
    assert maybe_word(still_a_maybe)


OVERLOOKED = read(None, None)  # sarvam-105b found no time in the reply.


@pytest.mark.parametrize(
    "reply",
    ["ho 6 vajta jamel mala", "ho 6 vage jamel", "हो, ६ वाजता जमेल", "Haan ji, 6baje aa jaungi!"],
)
async def test_a_time_that_sarvam_overlooked_is_still_heard(fake_sarvam, reply):
    sarvam, _ = fake_sarvam(answer=YES, chat=OVERLOOKED)
    verdict = await judge_reply(sarvam, "6 baje?", reply, SIX_PM, TODAY)
    assert (verdict.outcome, verdict.offered_time) == ("confirmed", time(18))
    assert verdict.checks[-1].detail == "Asked for 6 PM, they said 6 PM"


@pytest.mark.parametrize(
    "prism",
    [
        {"answer": FAIRLY_SURE},
        {"answer": VAGUE},
        {"answer": YES, "contradiction": 0.6},
        {"answer": YES, "maybe": 0.6},
        {"answer": YES, "holds_back": 0.6},
        {"answer": YES, "other_time": 0.6},
    ],
)
async def test_reading_the_time_ourselves_replaces_no_other_check(fake_sarvam, prism):
    sarvam, _ = fake_sarvam(chat=OVERLOOKED, **prism)
    verdict = await judge_reply(sarvam, "6 baje?", "ho 6 vajta jamel mala", SIX_PM, TODAY)
    assert verdict.outcome == "unclear"


async def test_a_time_that_sarvam_did_read_is_never_replaced(fake_sarvam):
    sarvam, _ = fake_sarvam(answer=YES, chat=read("6 baje", period="morning", period_words="aa"))
    verdict = await judge_reply(sarvam, "6 baje?", "6 baje aa jaungi", SIX_PM, TODAY)
    # It read 6 in the morning, and Prism heard no other time. The two disagree, so we ask.
    assert verdict.outcome == "unclear"


@pytest.mark.parametrize(
    "reply",
    [
        # Another time, or the same number for something else.
        "Haan, subah 6 baje aa jaungi",
        "सुबह 6 बजे आ जाऊंगी",
        "Haan, 6 baje ke baad aaungi",
        "6 vajta nantar yete",
        "Haan, saadhe 6 baje aaungi",
        "Haan, 6 baje nahi, saat baje aaungi",
        "6 nahi, 7 vajta yete",
        "Haan, 6:30 baje aaungi",
        "Haan, 7 baje aaungi",
        "Haan, 16 baje aaungi",
        "Haan, 30 baje aaungi",
        "Haan, 6 baje aaungi, 7",
        "Haan, 6½ baje aaungi",
        "Haan, 6+ baje aaungi",
        "Haan, 6 log ka khana, aa jaungi",
        "Haan aaungi, 6",
        "6 baje jaungi",
        # Another day.
        "Parso 6 baje aaungi",
        "Somvaar 6 baje pakka",
        # No promise.
        "6 baje",
        "Haan haan",
        "Haan aa jaungi",
        "6 baje aaungi kya",
        "6 baje aaungi?",
        "6 vajta jamla tar yete",
        "Haan 6 baje aaungi, thoda late hoga",
        "Haan 6 baje aaungi, agar baarish nahi hui",
    ],
)
def test_one_word_we_do_not_know_is_enough_to_ask_again(reply):
    assert not says_yes_to(reply, time(18))


def test_only_the_time_we_asked_for():
    assert says_yes_to("Haan, 6 baje aaungi", time(6))
    assert says_yes_to("Haan, 18 baje aaungi", time(18))
    assert says_yes_to("Ho, 6:30 vajta yete", time(18, 30))
    assert not says_yes_to("Ho, 6 vajta yete", time(18, 30))


@pytest.mark.parametrize("language", sorted({language for language, answer in SCRIPT}))
def test_we_can_read_a_plain_yes_in_every_language(language):
    assert says_yes_to(SCRIPT[language, "yes"].text.format(time=6), time(18))
    assert not says_yes_to(SCRIPT[language, "no"].text, time(18))


def test_no_practice_reply_that_is_not_a_yes_gets_through():
    evals = Path(__file__).parent.parent / "evals"
    replies = [
        reply
        for file in ("replies_dev.json", "replies_languages.json")
        for reply in json.loads((evals / file).read_text())["replies"]
    ]
    read_by_us = [reply for reply in replies if says_yes_to(reply["reply"], time(18))]
    assert len(read_by_us) > 20
    assert {reply["expected"] for reply in read_by_us} == {"confirmed"}


@pytest.mark.parametrize("can_accept", [False, True])
def test_a_question_is_never_a_yes(can_accept):
    """ "हाँ, कल शाम 6 बजे आ जाओगी?" was booked as a real yes."""
    verdict = decide(YES, 0.1, 0.1, None if can_accept else heard(), SIX_PM, TODAY)
    assert verdict.outcome == ("unclear" if can_accept else "confirmed")
    not_a_question(verdict)
    assert (verdict.outcome, verdict.firm, verdict.can_accept) == ("unclear", False, False)


def test_an_offer_asked_as_a_question_stays_an_offer():
    verdict = decide(YES, 0.1, 0.9, heard(hour=7), SIX_PM, TODAY)
    not_a_question(verdict)
    assert verdict.outcome == "counter_offer"


@pytest.mark.parametrize(
    ("reply", "outcome"),
    [
        ("हाँ, कल शाम 6 बजे आ जाओगी?", "unclear"),
        ("कल शाम 6 बजे आ जाओगी?!", "unclear"),
        ("Haan, 6 baje aa jaogi?", "unclear"),
        ("Haan. Chhe baje aa jaogi?", "unclear"),
        ("Should I come at 6 p.m.?", "unclear"),
        ("6 baje... aa jaogi?", "unclear"),
        ("Haan, 6 baje aa jaogi, theek hai?", "unclear"),
        # "Is 6 OK?" has no promise in it.
        ("Haan, kal 6 baje theek hai?", "unclear"),
        ("6 baje aaungi, madam?", "unclear"),
        ("Haan, 6 baje aa jaungi, theek hai?", "confirmed"),
        ("हां, 6 बजे आ जाऊंगी, ठीक है ना?", "confirmed"),
        ("हो, 6 वाजता येते, चालेल ना?", "confirmed"),
        ("Yes, I'll come at 6 p.m., ok?", "confirmed"),
        ("ठीक. 6 बजे आऊंगी. कितने लोग हैं?", "confirmed"),
        ("Kal 6 baje. Aa jaogi kya?", "unclear"),
        ("6 baje? Haan, 6 baje aaungi.", "confirmed"),
        ("6 baje? Haan, aa jaungi.", "confirmed"),
        ("हेलो? हां, 6 बजे आ जाऊंगी", "confirmed"),
        ("Haan, kyun nahi? 6 baje aaungi", "confirmed"),
        ("6 baje aa jaungi. Kitne log hain?", "confirmed"),
    ],
)
async def test_only_a_question_about_the_time_is_not_a_yes(fake_sarvam, reply, outcome):
    sarvam, _ = fake_sarvam(answer=YES, chat=read(time_words=reply))
    verdict = await judge_reply(sarvam, "Kal 6 baje?", reply, SIX_PM, TODAY)
    assert verdict.outcome == outcome


# What Prism really gave "7 नाही 8 वाजता येते" on 27 Dec 2026.
ONLY_THE_NO = {"confirmed": 0.17, "declined": 0.80, "unclear": 0.03}


@pytest.mark.parametrize(
    ("reply", "quoted", "hour", "day_words", "other_time", "outcome", "settled"),
    [
        # Our own code sees the promise, whatever Prism makes of it.
        ("6 नाही 8 वाजता येते।", "8 वाजता", 8, None, 0.1, "counter_offer", True),
        ("6 nahi, 8 baje pakka aa jaungi", "8 baje", 8, None, 0.1, "counter_offer", True),
        ("6 ला नाही, आठ वाजता येऊ शकते", "आठ वाजता येऊ शकते", 8, None, 0.1, "counter_offer", True),
        ("Kal nahi, parso aaungi", None, None, "parso", 0.1, "counter_offer", False),
        # No promise next to it, so Prism has to hear the offer, and we ask them again.
        ("6 baje nahi. 8 baje chalega?", "8 baje", 8, None, 0.9, "counter_offer", False),
        # Prism really missed this one, but heard it with "Nahi," in front.
        ("6 baje nahi. 8 baje chalega?", "8 baje", 8, None, 0.1, "counter_offer", False),
        ("6 baje nahi aa paungi, 8 baje aa jaun?", "8 baje", 8, None, 0.1, "counter_offer", False),
        ("6 नाही, 8 वाजता चालेल का?", "8 वाजता", 8, None, 0.1, "counter_offer", False),
        # The same reply went wrong whenever the model quoted all of it, or found no time.
        ("6 baje nahi. 8 baje chalega?", "8 baje chalega", 8, None, 0.1, "counter_offer", False),
        ("6 baje nahi. 8 baje chalega?", "8 baje chalega?", 8, None, 0.1, "counter_offer", False),
        ("6 नाही, 8 वाजता चालेल का?", "8 वाजता चालेल का", 8, None, 0.1, "counter_offer", False),
        ("6 baje nahi. 8 baje chalega?", None, None, None, 0.1, "counter_offer", False),
        ("6 baje nahi. 8 baje chalega?", "6 baje", 6, None, 0.1, "counter_offer", False),
        ("6 baje nahi. saadhe 8 baje chalega?", None, None, None, 0.1, "declined", False),
        ("6 baje nahi. 8 bhi nahi chalega", "8", 8, None, 0.1, "declined", False),
        # Another time, but no offer.
        ("Nahi aaungi, 8 baje gaon jaana hai", "8 baje", 8, None, 0.1, "declined", False),
        ("8 baje bhi nahi aaungi", "8 baje", 8, None, 0.1, "declined", False),
        ("6টায় না, 8টায় আসব না", "8টায়", 8, None, 0.1, "declined", False),
        ("Kal nahi aaungi", None, None, "Kal", 0.1, "declined", False),
        # A model that makes up the words is not believed.
        ("Nahi aaungi", "8 baje", 8, None, 0.9, "declined", False),
    ],
)
async def test_a_no_with_another_time_in_it_is_an_offer(
    fake_sarvam, reply, quoted, hour, day_words, other_time, outcome, settled
):
    day = {"parso": "parso", "Kal": "kal"}.get(day_words, "not_stated")
    chat = read(quoted, hour, day_words=day_words, day=day)
    sarvam, _ = fake_sarvam(answer=ONLY_THE_NO, chat=chat, other_time=other_time)
    planned = datetime.combine(TODAY + timedelta(days=1), time(18))
    verdict = await judge_reply(sarvam, "Kal 6 baje?", reply, planned, TODAY)
    assert (verdict.outcome, verdict.settled) == (outcome, settled)
    if settled:
        assert verdict.offered_time == time(20)


# What Prism really gave these on 27 Dec 2026. The same reply got another first place in every run.
@pytest.mark.parametrize(
    ("reply", "answer", "maybe", "outcome", "settled"),
    [
        ("6 nahi, 8 vajta chalel?", (0.17, 0.36, 0.47), 0.1, "counter_offer", False),
        ("6 nahi, 8 vajta chalel?", (0.26, 0.38, 0.36), 0.7, "counter_offer", False),
        ("6 nahi, 8 vajta chalel?", (0.51, 0.45, 0.04), 0.1, "counter_offer", False),
        # Yes first, and a maybe as well.
        ("6 nahi, 8 vajta chalel?", (0.51, 0.45, 0.04), 0.7, "counter_offer", False),
        ("6 nahi, 8 baje aaungi", (0.51, 0.45, 0.04), 0.7, "unclear", False),
        ("6 नाही 8 वाजता येते।", (0.51, 0.45, 0.04), 0.1, "counter_offer", True),
        ("6 नाही 8 वाजता येते।", (0.17, 0.36, 0.47), 0.1, "counter_offer", False),
        # An unclear reply with anything else in it stays unclear.
        ("6 nahi, 8 baje chalega agar bus mili", (0.03, 0.04, 0.93), 0.1, "unclear", False),
        ("8 baje bata dungi", (0.03, 0.04, 0.93), 0.1, "unclear", False),
        ("6 nahi, 8 baje aaungi", (0.03, 0.04, 0.93), 0.7, "unclear", False),
    ],
)
@pytest.mark.parametrize("found", [True, False])
async def test_an_offer_we_can_read_ourselves_never_depends_on_the_models(
    fake_sarvam, reply, answer, maybe, outcome, settled, found
):
    quoted = "8 वाजता" if "वाजता" in reply else "8 vajta" if "vajta" in reply else "8 baje"
    chat = read(quoted, 8) if found else read(None, None)
    probabilities = dict(zip(("confirmed", "declined", "unclear"), answer))
    sarvam, _ = fake_sarvam(answer=probabilities, chat=chat, other_time=0.1, maybe=maybe)
    verdict = await judge_reply(sarvam, "Kal 6 baje?", reply, SIX_PM, TODAY)
    assert (verdict.outcome, verdict.settled) == (outcome, settled)
    if outcome == "counter_offer":
        assert verdict.offered_time == time(20)


@pytest.mark.parametrize(
    ("reply", "quoted"),
    [
        ("Haan, 6 baje ke baad aaungi", "6 baje"),
        ("हाँ, 6 बजे के बाद आ जाऊँगी", "6 बजे"),
        ("हो, ६ वाजल्यानंतर येते", "६"),
        ("Yes, I will come after 6", "6"),
        ("சரி, 6 மணிக்கு அப்புறம் வரேன்", "6 மணிக்கு"),
        ("சரி, 6 மணிக்கு அப்புறமா வரேன்", "6 மணிக்கு"),
        ("ಹೂಂ, 6 ಗಂಟೆ ಆದಮೇಲೆ ಬರ್ತೀನಿ", "6 ಗಂಟೆ"),
        ("হ্যাঁ, 6টার পরে আসব", "6টার"),
        ("হ্যাঁ, 6 টার পরে আসব", "6 টার"),
        ("Haan, 6 ke bad aaungi", "6"),
        ("Haan, chhe ke baad aaungi", "chhe"),
    ],
)
async def test_after_six_is_not_a_yes_to_six(fake_sarvam, reply, quoted):
    # The live site booked the first two for 6 PM on 27 Dec 2026.
    sarvam, _ = fake_sarvam(answer=YES, chat=read(quoted, 6), other_time=0.1)
    verdict = await judge_reply(sarvam, "Kal 6 baje?", reply, SIX_PM, TODAY)
    assert (verdict.outcome, verdict.shaky, verdict.settled) == ("unclear", True, False)


# No native speaker has checked these. A miss books someone for a time they never agreed to.
@pytest.mark.parametrize(
    "reply",
    """6 baje ke bad aaungi | 6 baje ke thoda baad aaungi | 6 p.m. ke baad aaungi | 6.30 ke baad aaungi
    chhe baje ke baad aaungi | छह के बाद आऊंगी | 6 बजे के थोड़ा बाद आऊंगी
    6 च्या नंतर येते | 6 वाजेनंतर येते | 6 vajtachya nantar yete
    6 ಗಂಟೆ ಆದ ಮೇಲೆ ಬರ್ತೀನಿ | 6 ಗಂಟೆ ಆದ್\u200cಮೇಲೆ ಬರ್ತೀನಿ | 6 ಗಂಟೆಯ ನಂತರ ಬರ್ತೀನಿ | 6 gante mele bartini
    6 மணிக்கு அப்பறமா வரேன் | 6 மணிக்கு மேல வரேன் | 6 manikku appuramaa varen | 6 manikku mela varen
    6 గంటల తర్వాత వస్తాను | 6 గంటలు దాటాక వస్తాను | 6 gantala tarvatha vastanu
    6 টার একটু পরে আসব | ছটার পরে আসব | 6 tar pore asbo | 6 વાગ્યા બાદ આવીશ | 6 vagya pachhi aavish
    6 മണി കഴിഞ്ഞിട്ട് വരാം | 6 മണിക്ക് ശേഷം വരാം | 6 mani kazhinju varam
    6 ਵਜੇ ਦੇ ਬਾਅਦ ਆਵਾਂਗੀ | 6 vaje ton baad aavangi | 6 ଟା ପରେ ଆସିବି | 6 ta pare asibi
    I'll come sometime after around 6 | I'll come past six | I'll come 6 onwards
    I'll come after one | I'll come after 6 madam | I'll come after 6 or 7 tomorrow""".replace(
        "\n", "|"
    ).split("|"),
)
def test_after_six_in_many_wordings(reply):
    assert late_word(reply)


async def test_after_eight_is_an_offer_that_we_settle_in_another_call(fake_sarvam):
    answer = {"confirmed": 0.64, "declined": 0.31, "unclear": 0.05}
    sarvam, _ = fake_sarvam(answer=answer, chat=read("8 baje", 8), other_time=0.9)
    reply = "6 nahi, 8 baje ke baad aaungi"
    verdict = await judge_reply(sarvam, "Kal 6 baje?", reply, SIX_PM, TODAY)
    assert (verdict.outcome, verdict.settled) == ("counter_offer", False)


@pytest.mark.parametrize(
    "reply",
    [
        "Haan, 6 baje aaungi, uske baad bazaar jaungi",
        "6 baje aa jaungi. Baad mein baat karte hain",
        # The next sentence starts with "later".
        "Theek hai 6 baje. Baad mein baat karti hoon",
        "Theek hai 6 baje, baad mein baat karti hoon",
        "Haan 6. Baad mein baat karti hoon",
        "ठीक है 6 बजे। बाद में बात करती हूं",
        "சரி 6 மணிக்கு. அப்புறம் பேசலாம்",
        "হ্যাঁ, 6টায়। পরে কথা হবে",
        "సరే 6 గంటలకు. తర్వాత మాట్లాడతా",
        "હા 6 વાગ્યે. પછી વાત કરું",
        "OK, 6 o'clock. After that I have to leave",
        "I'll come at half past 6",
        "I'll come at 6, after one house",
        "I'll come at 6 after 2 or 3 more houses",
        "6 baje aaungi, ek ghar ke baad",
        "6 baje badam lekar aaungi",
        "I'll come at 6, after lunch",
        "6 baje se pehle aa jaungi",
        "6টায় পরোটা বানাব",
        "6 baje mela hai",
    ],
)
def test_after_something_else_is_not_late(reply):
    assert late_word(reply) is None


@pytest.mark.parametrize(
    "reply",
    ["Theek hai 6 baje. Baad mein baat karti hoon", "I'll come at 6, after one house"],
)
async def test_after_something_else_does_not_hold_a_clear_yes_back(fake_sarvam, reply):
    quoted = "6 baje" if "baje" in reply else "6"
    sarvam, _ = fake_sarvam(answer=YES, chat=read(quoted, 6), other_time=0.1)
    verdict = await judge_reply(sarvam, "Kal 6 baje?", reply, SIX_PM, TODAY)
    assert verdict.outcome == "confirmed"


@pytest.mark.parametrize(
    ("reply", "quoted", "settled"),
    [
        ("8 baje chalega?", "8 baje", False),
        # Speech to text can lose the question mark.
        ("8 baje chalega", "8 baje", False),
        ("Kal subah nahi, shaam 8 baje chalega bhabhi", "8 baje", False),
        ("8 baje aa jaun?", "8 baje", False),
        ("Can I come at 8?", "8", False),
        ("8 மணிக்கு வரட்டுமா?", "8 மணிக்கு", False),
        ("Kya main 8 baje aa sakti hoon", "8 baje", False),
        ("8 baje aaungi, theek hai?", "8 baje", False),
        ("8 baje aaungi. Chalega?", "8 baje", False),
        # They promise it, and ask about something else or about nothing.
        ("8 baje aaungi", "8 baje", True),
        ("8 baje aaungi. Kitne log hain?", "8 baje", True),
        ("8 baje aaungi. Khane mein kya banau?", "8 baje", True),
        ("6 baje? Nahi, 8 baje aaungi.", "8 baje", True),
        ("6 baje nahi chalega. 8 baje aaungi.", "8 baje", True),
    ],
)
@pytest.mark.parametrize("answer", [YES, ONLY_THE_NO])
async def test_a_question_about_another_time_always_needs_another_call(
    fake_sarvam, reply, quoted, settled, answer
):
    # The helper never hears the user's OK. So for "will 8 do?" we have to call and tell them.
    sarvam, _ = fake_sarvam(answer=answer, chat=read(quoted, 8), other_time=0.9)
    verdict = await judge_reply(sarvam, "Kal 6 baje?", reply, SIX_PM, TODAY)
    assert (verdict.outcome, verdict.offered_time) == ("counter_offer", time(20))
    assert (verdict.settled, verdict.checks[0].passed) == (settled, settled)
    if not settled:
        assert verdict.checks[0].detail == "They asked if another time is OK"


def test_what_does_not_suit_them_is_not_a_question():
    assert not waits_for_an_answer("8 baje aaungi, 6 baje nahi chalega")
    assert waits_for_an_answer("6 baje nahi, 8 baje aaungi, chalega")


async def test_the_checks_never_claim_a_no_that_was_not_said(fake_sarvam):
    sarvam, _ = fake_sarvam(answer=ONLY_THE_NO, chat=read("8 baje", 8), other_time=0.9)
    verdict = await judge_reply(sarvam, "Kal 6 baje?", "8 baje aaungi", SIX_PM, TODAY)
    assert verdict.checks[0].detail == "They offered another time, not ours"


async def test_an_offer_in_a_no_needs_the_other_checks_too(fake_sarvam):
    reply, chat = "6 nahi, 8 baje aaungi", read("8 baje", 8)
    for changes in ({"contradiction": 0.9}, {"maybe": 0.9}):
        sarvam, _ = fake_sarvam(answer=ONLY_THE_NO, chat=chat, other_time=0.9, **changes)
        verdict = await judge_reply(sarvam, "Kal 6 baje?", reply, SIX_PM, TODAY)
        assert verdict.outcome == "declined"


@pytest.mark.parametrize(
    ("reply", "outcome"),
    [
        # Prism gave one like it a 73% chance of being only a maybe. We ask again anyway.
        ("6 nahi, 8 vajta chalel?", "counter_offer"),
        ("6 baje nahi, 8 baje chalega", "counter_offer"),
        ("6 nahi, 8 baje aapko chalega kya, bhabhi?", "counter_offer"),
        ("6 baje nahi ho payega, 8 baje chalega?", "counter_offer"),
        ("6 nahi, 8 baje chalega na?", "counter_offer"),
        # Prism is right here, there is a condition in it.
        ("6 nahi, 8 baje chalega agar bus mili", "declined"),
        ("6 nahi, koshish karungi, 8 baje chalega", "declined"),
        ("6 nahi, 8 baje ke baad chalega", "declined"),
        ("6 baje mushkil hoga, 8 baje chalega?", "declined"),
        # Here they say so themselves.
        ("6 nahi, 8 baje chalega shayad", "declined"),
        ("6 nahi, dekhti hoon, 8 baje chalega?", "declined"),
    ],
)
async def test_will_that_do_is_an_offer_even_if_prism_hears_a_maybe(fake_sarvam, reply, outcome):
    quoted = "8 vajta" if "vajta" in reply else "8 baje"
    sarvam, _ = fake_sarvam(answer=ONLY_THE_NO, chat=read(quoted, 8), other_time=0.1, maybe=0.73)
    verdict = await judge_reply(sarvam, "Kal 6 baje?", reply, SIX_PM, TODAY)
    assert (verdict.outcome, verdict.settled) == (outcome, False)


@pytest.mark.parametrize(
    ("reply", "quote", "proposed"),
    [
        ("6 nahi, 8 baje chalega na?", "8 baje", True),
        ("6 nahi, 8 baje chalega na?", "8 baje chalega", True),
        ("6 nahi, 8 baje chalega na?", "8 baje chalega na", True),
        ("6 नहीं, 8 बजे चलेगा ना?", "8 बजे", True),
        ("6 nahi, 8 baje chalega nahi", "8 baje chalega", False),
        ("6 nahi, 8 baje nahi chalega na", "8 baje nahi chalega na", False),
        ("6 nahi, 8 baje ke baad chalega", "8 baje ke baad chalega", False),
        ("Na 6 baje, na 8 baje chalega", "8 baje", False),
    ],
)
def test_na_after_will_that_do_is_not_a_no(reply, quote, proposed):
    assert proposed_at(reply, [quote]) == proposed
    if proposed:
        assert may_offer(reply)


@pytest.mark.parametrize(
    ("reply", "clock"),
    [
        ("6 baje nahi. 7 baje chalega?", (7, 0)),
        ("6 baje nahi aa paungi, 8 baje aa jaun?", (8, 0)),
        ("6 नाही, ७ वाजता चालेल का?", (7, 0)),
        ("6 nahi, 7:30 chalega?", (7, 30)),
        # We don't know every word, or it isn't one clear time.
        ("6 nahi, saadhe 7 baje chalega?", None),
        ("6 nahi, 7½ baje chalega?", None),
        ("6 baje nahi, subah 7 baje chalega?", None),
        ("Aaj nahi, kal 7 baje chalega?", None),
        ("6-7 baje chalega?", None),
        ("6 nahi, 70 chalega?", None),
        ("6 nahi, 7 baje bhi nahi chalega", None),
        ("6 nahi, 7 baje chalega agar gaadi mili", None),
        ("6 nahi, 7 baje ke baad chalega", None),
        ("Na 6 baje, na 7 baje chalega", None),
        ("6 baje nahi hoga, 7 baje chalega na didi?", (7, 0)),
        ("6 nahi, 7 baje chalega na, nahi toh kal", None),
        ("Nahi, nahi chalega", None),
    ],
)
def test_we_read_the_offered_time_ourselves_only_if_we_know_every_word(reply, clock):
    assert proposed_time(reply) == clock


@pytest.mark.parametrize(
    ("reply", "looks"),
    [
        ("6 baje nahi, bachche ko chhodke 8 baje aaungi", True),
        ("Kal nahi, parso aa sakti hoon", True),
        ("Nahi, mujhe gaon jaana hai", False),
        ("नहीं जी, मैं नहीं आ पाऊंगी", False),
        ("আসব না", False),
    ],
)
async def test_a_plain_no_needs_no_second_request(fake_sarvam, reply, looks):
    sarvam, client = fake_sarvam(answer=NO, chat=read(None, None))
    verdict = await judge_reply(sarvam, "Kal 6 baje?", reply, SIX_PM, TODAY)
    assert (len(client.chat_requests), verdict.outcome) == (int(looks), "declined")


@pytest.mark.parametrize(
    ("reply", "quotes", "promised"),
    [
        ("6 nahi, 8 baje aaungi", ["8 baje"], True),
        ("Kal nahi, parso 8 baje aaungi", ["8 baje", "parso"], True),
        ("6 nahi, 8 baje tak aa jaungi", ["8 baje"], True),
        ("8 baje aaungi nahi", ["8 baje"], False),
        ("8টায় আসব না", ["8টায়"], False),
        ("8 baje nahi aaungi", ["8 baje"], False),
        ("6 nahi, 8 baje aaungi", ["8 baje aaungi"], True),
        ("6 nahi, 8 baje aaungi", ["6 nahi, 8 baje aaungi"], True),
        ("6 nahi, 8 baje bhi nahi aaungi", ["8 baje bhi nahi aaungi"], False),
        ("6 nahi, 8 baje ke baad aaungi", ["8 baje"], False),
        ("6 nahi, 8 baje ke baad aaungi", ["8 baje ke baad aaungi"], False),
        ("Na 6 baje, na 8 baje aaungi", ["8 baje"], False),
        ("8 baje gaon jaana hai, shaam ko aaungi", ["8 baje"], False),
        ("Nahi aaungi", ["8 baje"], False),
    ],
)
def test_a_promise_has_to_stand_right_after_the_time(reply, quotes, promised):
    assert promised_at(reply, quotes) == promised
