"""Which language the user speaks, so that GharSet can answer in the same one.

If they spoke, Dictate tells us. If they typed, we go by the script and a few common words. It is
only a first guess: the user can pick another language on the screen.
"""

import re

from app.household import ENGLISH, Language
from app.voice import CODES

# Dictate has its own code for Odia.
HEARD = {code: language for language, code in CODES.items()} | {"or-IN": "Odia", "en-IN": ENGLISH}

SCRIPTS = {
    "\u0900-\u0963\u0966-\u097f": "Hindi",
    "\u0980-\u09ff": "Bengali",
    "\u0a00-\u0a7f": "Punjabi",
    "\u0a80-\u0aff": "Gujarati",
    "\u0b00-\u0b7f": "Odia",
    "\u0b80-\u0bff": "Tamil",
    "\u0c00-\u0c7f": "Telugu",
    "\u0c80-\u0cff": "Kannada",
    "\u0d00-\u0d7f": "Malayalam",
}


def _words(text: str) -> set[str]:
    return set(re.split(r"[\s,.;:!?।]+", text.lower()))


# Hindi and Marathi share a script, and both are often typed in English letters.
MARATHI_WORDS = _words(
    "उद्या परवा आहे आहेत वाजता सांगा सांग यायला पाहिजे बोलाव बोलवा आणि साठी "
    "udya parva ahe ahet aahe aahet vajta vaajta sanga saang yayla pahije bolav bolva aani"
)
HINDI_WORDS = _words(
    "aaj kal parso parson baje ko hai hain aaye aana jaye jaaye bolo bol bulao bula kare karo "
    "karna subah dopahar shaam sham raat ghar mein liye nahi chahiye aur"
)


def language_heard(code: str | None) -> str | None:
    """Nothing for a language we can't speak."""
    return HEARD.get(code or "")


def language_of(text: str) -> str:
    """The language of a typed request."""
    words = _words(text)
    letters = {language: len(re.findall(f"[{s}]", text)) for s, language in SCRIPTS.items()}
    script = max(letters, key=letters.get)
    if letters[script] and script != "Hindi":
        return script
    if words & MARATHI_WORDS:
        return Language.MARATHI.value
    return Language.HINDI.value if letters[script] or words & HINDI_WORDS else ENGLISH
