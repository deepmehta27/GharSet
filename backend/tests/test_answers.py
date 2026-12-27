from datetime import time

import pytest

from app.answers import is_yes
from app.results import RESULTS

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
    ],
)
def test_nothing_else_books_anyone(said):
    assert not is_yes(said, SIX)


@pytest.mark.parametrize("language", RESULTS)
def test_our_own_question_is_never_an_answer(language):
    question = RESULTS[language].accept
    assert not is_yes(question, SIX)
    assert not is_yes(question.rstrip("?"), SIX)
