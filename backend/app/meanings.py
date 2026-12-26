"""What some short answers mean, written by us.

Most are the vague answers this app is about, and a translation can turn them into something else: Mayura
read "हो, बघते" ("yes, I'll see") as "Yes, I will". Everything else is still translated by Mayura.
"""

import re
from dataclasses import dataclass

from app.maybe import plain


@dataclass(frozen=True)
class Vague:
    yes: str
    yes_en: str
    see: str
    see_en: str


VAGUE = [
    # Hindi
    Vague(
        "हां, हाँ, हां जी, हाँ जी, जी, haan, haa, haan ji, ji",
        "Yes",
        "देखती हूं, देखती हूँ, देखता हूं, देखता हूँ, dekhti hoon, dekhti hu, dekhti hun, dekhta hoon, dekhta hu, dekhta hun",
        "I'll see",
    ),
    Vague("हां, हाँ, haan, theek hai, ठीक है", "OK", "देखते हैं, dekhte hain, dekhte hai", "let's see"),
    # Marathi
    Vague("हो, ho", "Yes", "बघते, बघतो, baghte, baghto, bagte", "I'll see"),
    Vague("हो, ho", "Yes", "बघू, baghu", "let's see"),
    Vague("ಹೂಂ, ಹೌದು, hoon, houdu", "Yes", "ನೋಡ್ತೀನಿ, ನೋಡುತ್ತೇನೆ, nodtini, nodthini", "I'll see"),  # Kannada
    Vague("சரி, sari", "OK", "பார்க்கலாம், பாக்கலாம், paakalam, parkalam", "let's see"),  # Tamil
    Vague("సరే, sare", "OK", "చూద్దాం, chuddam, choodam", "let's see"),  # Telugu
    Vague("আচ্ছা, হ্যাঁ, accha, hyan", "OK", "দেখি, দেখছি, dekhi, dekhchi", "let me see"),  # Bengali
    Vague("હા, ha", "Yes", "જોઈશ, joish", "I'll see"),  # Gujarati
    Vague("ആ, ശരി, aa, sari", "OK", "നോക്കാം, nokkam", "let me see"),  # Malayalam
    Vague("ਹਾਂ, haan", "Yes", "ਦੇਖਦੇ ਹਾਂ, ਵੇਖਦੇ ਹਾਂ, dekhde haan", "let's see"),  # Punjabi
    Vague("ହଁ, han", "Yes", "ଦେଖିବି, dekhibi", "I'll see"),  # Odia
]


def _again(yes: str) -> str:
    return yes if yes == "OK" else yes.lower()


def _known() -> dict[str, str]:
    known = {}
    for vague in VAGUE:
        yeses = [plain(word) for word in vague.yes.split(",")]
        sees = [plain(word) for word in vague.see.split(",")]
        for see in sees:
            known.setdefault(see, f"{vague.see_en[0].upper()}{vague.see_en[1:]}.")
            for yes in yeses:
                known.setdefault(f"{yes} {see}", f"{vague.yes_en}, {vague.see_en}.")
        for yes in yeses:
            known.setdefault(f"{yes} {yes}", f"{vague.yes_en}, {_again(vague.yes_en)}.")
    return known


_KNOWN = _known()
_MORE_YESES = "हा, yes, ok, okay, ठीक आहे, theek ahe, thik ahe, thik hai, hmm, हम्म, bilkul, बिल्कुल"
_YES_WORDS = {
    word
    for yeses in [_MORE_YESES, *(vague.yes for vague in VAGUE)]
    for yes in yeses.split(",")
    for word in plain(yes).split()
}


def only_yes(reply: str) -> bool:
    """A bare "haan" or "haan haan ji". People say it to be polite, so it never counts alone."""
    return all(word in _YES_WORDS for word in plain(reply).split())


# "6 nahi, 7 vajta yete". Mayura read this one as "6, not 7".
_CLOCK = r"(\d{1,2}(?::\d\d)?)"
_OFFER = re.compile(
    rf"{_CLOCK} nahi,? {_CLOCK} (?:vajta|baje) (?:nakki |pakka )?"
    r"(?:yete|yeto|yein|aaungi|aaunga)[.!]?"
)


def our_meaning(reply: str) -> str | None:
    if offer := _OFFER.fullmatch(reply.strip().casefold()):
        return f"Not at {offer[1]}. I'll come at {offer[2]}."
    return _KNOWN.get(plain(reply))
