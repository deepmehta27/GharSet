"""Words that sound like a yes and promise nothing: "I'll see", "let's see", "maybe".

"Haan, dekhti hoon" is the whole reason this app exists, so it doesn't depend on a model alone.
Prism took "ok, let's see at 6" for a yes in several languages. If one of these words is in the
reply, it is never confirmed. In Tamil "paakalam" can also mean "see you at 6". Then we ask once
more after a real yes, which is better than one wrong yes.
"""

import unicodedata

# Beginnings of words, because the ending changes with who is speaking. Forms like "dekhkar"
# (after looking) are left out on purpose.
_BEGINNINGS = {
    "Hindi": "देखत देखूं देखूँ देखें शायद dekht dekhu dekhe shayad",
    "Marathi": "बघत बघू बघेन बघीन पाहत पाहू कदाचित baght baghu baghen baghin kadachit",
    "Kannada": "ನೋಡ್ತ ನೋಡೋಣ ನೋಡುತ್ತ ನೋಡುವ ಬಹುಶಃ nodt nodon nodut nodth bahusha",
    "Tamil": (
        "பார்க்கலா பாக்கலா பார்க்கிற பார்க்குற பாக்குற பார்ப்ப ஒருவேளை "
        "paakal paakkal parkal paarkal pakkal paakur paappo oruvelai"
    ),
    "Telugu": "చూద్దా చూస్తా చూడాలి బహుశా chudda chood choosta chusta bahusa",
    "Bengali": "দেখি দেখছি দেখব দেখা হয়তো dekhi dekhch dekhb dekha hoyto",
    "Gujarati": "જોઈશ જોઈએ જોઉં કદાચ jois joie kadach",
    "Malayalam": "നോക്കാ നോക്കട്ടെ വരുമായിരിക്ക ചിലപ്പോ nokka varumayirik chilappo",
    "Punjabi": "ਦੇਖਦ ਵੇਖਦ ਦੇਖਾਂ ਵੇਖਾਂ ਦੇਖੂ ਸ਼ਾਇਦ dekhd vekhd vekhan vekhu",
    "Odia": "ଦେଖିବ ଦେଖୁଛ ଦେଖେ ବୋଧହୁଏ ହୁଏତ dekhib dekhuch bodhahue",
    "English": "maybe perhaps probably",
}


def _plain(text: str) -> str:
    return unicodedata.normalize("NFC", text).casefold()


_ALL = tuple(_plain(" ".join(_BEGINNINGS.values())).split())


def maybe_word(reply: str) -> str | None:
    """The first word in the reply that promises nothing, as they said it."""
    for word in reply.split():
        bare = word.strip(".,!?;:।…\"'“”‘’()-")
        if _plain(bare).startswith(_ALL):
            return bare
    return None
