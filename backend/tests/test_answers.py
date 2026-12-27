from datetime import time

import pytest

from app.answers import is_yes
from app.results import NAMES, RESULTS

SIX = time(18)


@pytest.mark.parametrize(
    "said",
    [
        # "Yes, that works", in all 10 languages.
        "हां चलेगा।",
        "Haan chalega",
        "haan",
        "हां जी, ठीक है",
        "Theek hai, book kar do",
        "चल जाएगा",
        "कर दो",
        "हो, चालेल",
        "ಹೌದು, ಪರವಾಗಿಲ್ಲ",
        "சரி, பரவாயில்லை",
        "சரியா இருக்கும்",
        "సరే, పర్వాలేదు",
        "হ্যাঁ, চলবে",
        "હા, ચાલશે",
        "അതെ, മതി",
        "ਹਾਂ ਜੀ, ਚੱਲੇਗਾ",
        "ହଁ, ଚଳିବ",
        "Yes, that works for me.",
        "OK, book it",
        "All right",
        # With the time we asked about.
        "हां, 6 बजे चलेगा",
        "haan 6 baje theek hai",
        "OK, 6 o'clock",
        "6 बजे ठीक है",
        "হ্যাঁ, 6টায় চলবে",
        "haan 18 baje",
        # A yes with something next to it that isn't one.
        "अच्छा, ठीक है",
        "Achha haan",
        "আচ্ছা, ঠিক আছে",
        "बरं, चालेल",
        "Yes please",
        "That's correct",
        "Yes, it is fine",
        "do it",
    ],
)
def test_a_plain_yes_counts(said):
    assert is_yes(said, SIX)


@pytest.mark.parametrize(
    "said",
    [
        "",
        "...",
        "नहीं",
        "haan nahi",
        "nahi chalega",
        "નહીં ચાલે",
        "cancel kar do",
        "jaane do",
        "rehne do",
        "haan, dekhte hain",
        "haan, par thoda late",
        # Another time, or one that may be another one.
        "haan 7 baje",
        "haan, subah 6 baje",
        "haan 6 ya 7 baje",
        # Not an answer to us.
        "didi",
        "ji madam",
        "hmm",
        "हम्म",
        "do",
        "haan mummy bol rahi hoon",
        "theek hai?",
        "ठीक है ना?",
        # "Oh, I see", also with the time.
        "अच्छा",
        "Achha",
        "achha achha",
        "अच्छा जी",
        "accha 6 baje",
        "আচ্ছা",
        "ਅੱਛਾ",
        "बरं",
        # Questions, when we didn't hear the "?".
        "is that correct",
        "Is this correct.",
        "is it OK",
        "is it done",
        "is that right",
        "OK, is it confirmed",
        # Only a piece of a phrase that we know.
        "कर",
        "kar",
        "din",
        "right",
        "ahead",
        "book",
        # More than one time, or one we can't read.
        "haan 6-7 baje",
        "haan 6 baje 7 baje",
        "haan 6 baje 7",
        "haan 6½ baje",
        "haan 6",
    ],
)
def test_nothing_else_books_anyone(said):
    assert not is_yes(said, SIX)


def test_half_past_is_another_time():
    assert is_yes("haan 6:30 baje", time(18, 30))
    assert not is_yes("haan 6:30 baje", SIX)
    assert not is_yes("haan 6 baje", time(18, 30))


REKHA = tuple({names["h2"] for names in NAMES.values()})


@pytest.mark.parametrize(
    "said",
    [
        "Haan",
        "हां, कर दो",
        "Haan, Rekha ko phone karo",
        "हाँ, रेखा को फ़ोन कर दो।",
        "हो, रेखाला फोन करा",
        "haan unko ek baar phir call karo",
        "phone lagao",
        "Yes, call Rekha.",
        "Yes, call her again",
        "ಹೌದು, ಫೋನ್ ಮಾಡಿ",
        "சரி, ஃபோன் பண்ணுங்க",
        "అవును, ఫోన్ చేయండి",
        "হ্যাঁ, ফোন করুন",
        "હા, ફોન કરો",
        "ശരി, വിളിച്ചോളൂ",
        "ਹਾਂਜੀ, ਫ਼ੋਨ ਕਰੋ",
        "ହଁ, ଫୋନ କରନ୍ତୁ",
    ],
)
def test_a_yes_to_a_call(said):
    assert is_yes(said, SIX, REKHA)


@pytest.mark.parametrize(
    "said",
    [
        "Nahi",
        "Phone mat karo",
        "फोन मत करो",
        "Haan, Sunita ko phone karo",
        "Haan, Lakshmi",
        "Rekha",
        "call",
        "phir se",
        "Haan, par baad mein karo",
        "Haan? Phone karo?",
        "Don't call her",
        "अच्छा",
        "Papa ko phone karo",
    ],
)
def test_nothing_else_calls_anyone(said):
    assert not is_yes(said, SIX, REKHA)


def test_do_call_books_nobody():
    assert not is_yes("haan phone karo", SIX)


@pytest.mark.parametrize("language", RESULTS)
def test_the_end_of_our_own_question_calls_nobody(language):
    lines, name = RESULTS[language], NAMES[language]["h2"]
    for question in (lines.call_again, lines.call_backup.format(backup=name)):
        words = question.rstrip("?").split()
        for start in range(len(words)):
            for end in range(start + 1, len(words) + 1):
                assert not is_yes(" ".join(words[start:end]), SIX, REKHA)


@pytest.mark.parametrize("language", RESULTS)
def test_our_own_question_is_never_an_answer(language):
    question = RESULTS[language].accept
    assert not is_yes(question, SIX)
    assert not is_yes(question.rstrip("?"), SIX)
