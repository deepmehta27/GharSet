"""Words that sound like a yes and promise nothing: "I'll see", "let's see", "maybe".

"Haan, dekhti hoon" is the whole reason this app exists, so it doesn't depend on a model alone.
Prism took "ok, let's see at 6" for a yes in several languages. If one of these words is in the
reply, it is never confirmed. In Tamil "paakalam" can also mean "see you at 6". Then we ask once
more after a real yes, which is better than one wrong yes.

"I'll be late" is here too. It can be a real yes, but not to the time we asked for.
"""

import re
import unicodedata

# Only the part of a word that never changes, because the ending depends on who is speaking.
# They count anywhere, also in the middle of a word: people forget spaces, and Tamil or Malayalam
# often join two words. Forms like "dekhkar" (after looking) are left out on purpose.
_PARTS = {
    "Hindi": (
        "देखत, देखूं, देखूँ, देखें, देखेंग, देख लू, देख ले, देखा जा, शायद, "
        "dekht, dekhu, dekhe, dekh lu, dekh le, dekha ja, shayad"
    ),
    "Marathi": "बघत, बघू, बघेन, बघीन, पाहत, पाहू, कदाचित, baght, baghu, baghen, baghin, bagte, kadachit",
    "Kannada": "ನೋಡ್ತ, ನೋಡೋಣ, ನೋಡುತ್ತ, ನೋಡುವ, ಬಹುಶಃ, nodt, nodon, nodut, noodt, noodon, bahusha",
    "Tamil": (
        "பார்க்கலா, பாக்கலா, பார்க்கிற, பார்க்குற, பாக்குற, பார்ப்ப, பாப்ப, ஒருவேளை, "
        "paakal, paakkal, pakala, pakkala, parkala, paarkal, paakur, paappo, paapo, pappom, "
        "parpom, paarpo, oruvelai"
    ),
    "Telugu": (
        "చూద్దా, చూస్తా, చూడాలి, బహుశా, "
        "chudda, choodda, chooda, chusta, chustha, choosta, choostha, bahusa"
    ),
    # Not "dekha hobe", which is "see you".
    "Bengali": "দেখি, দেখছি, দেখব, দেখা যা, হয়তো, dekhi, dekhch, dekhb, hoyto",
    "Gujarati": "જોઈશ, જોઈએ, જોઉં, જોઈ લ, કદાચ, joish, joie, joiy, joi la, joi le, kadach",
    "Malayalam": "നോക്കാ, നോക്കട്ടെ, വരുമായിരിക്ക, ചിലപ്പോ, nokka, noka, varumayirik, chilappo",
    "Punjabi": (
        "ਦੇਖਦ, ਵੇਖਦ, ਦੇਖਾਂ, ਵੇਖਾਂ, ਦੇਖੂ, ਵੇਖੂ, ਦੇਖ ਲ, ਵੇਖ ਲ, ਸ਼ਾਇਦ, "
        "dekhd, vekhd, dekhang, vekhan, vekhu, vekh la, vekh le"
    ),
    "Odia": "ଦେଖିବ, ଦେଖୁଛ, ଦେଖେ, ଦେଖାଯ, ଦେଖା ଯ, ବୋଧହୁଏ, ହୁଏତ, dekhib, dekhaja, bodhahue",
    "English": "maybe, may be, perhaps, probably, let me see, let's see, lets see, let us see",
}
# "I'll see", but not "I'll see you at 6".
_WILL_SEE = r"(?:'ll|\bwill) see\b(?! (?:you|u)\b)"

# These look like one of the words above and mean something else. Only they are let through: any
# other word in the reply still counts, and Prism still has to call it a clear yes.
_SOMETHING_ELSE = re.compile(
    r"பாப்பா"  # Child
    r"|നോക്കാ(?:ൻ|ന്)|\bnokkan\b"  # To look after
    r"|\bkha+na (?:main |mai |me )?dekh l|खाना (?:मैं )?देख ल"  # I'll take care of the food
    r"|\bdekhi(?:ye|e)\b"  # Look, ...
)


def plain(text: str) -> str:
    """Only letters, in one spelling, with one space for anything else between them."""
    text = unicodedata.normalize("NFC", text).casefold().replace("’", "'")
    letters = ""
    for c in text:
        # Invisible joiners only change how a word is drawn.
        if c not in "\u200c\u200d":
            letters += c if c == "'" or unicodedata.category(c)[0] in "LM" else " "
    return " ".join(letters.split())


_MAYBE = re.compile(
    "|".join(
        [re.escape(plain(part)) for parts in _PARTS.values() for part in parts.split(",")]
        + [_WILL_SEE]
    )
)


# In our own scripts these count anywhere in a word, in English letters only at its start ("plate").
# "I won't be late" is caught as well. Then the user decides, which costs one tap.
_LATE_PARTS = (
    "देर, लेट, विलंब, टाइम लग, टाईम लाग, समय लग, उशीर, उशिर, वेळ लाग, "  # Hindi, Marathi
    "ತಡ, ಲೇಟ, தாமத, லேட், நேரமாகு, நேரம் ஆகு, ఆలస్య, లేట, "  # Kannada, Tamil, Telugu
    "দেরি, দেরী, লেট, મોડું, મોડી, મોડા, મોડો, લેટ, "  # Bengali, Gujarati
    "വൈക, വൈകി, താമസ, ലേറ്റ, ਦੇਰ, ਲੇਟ, ଡେରି, ବିଳମ୍ବ, ଲେଟ"  # Malayalam, Punjabi, Odia
)
_LATE_IN_ENGLISH_LETTERS = (
    r"late|delay|der\b|deri|dheri|let ho|time lag|samay lag|ushir|usheer|ushee|vel lag"
    r"|tada ?[av]|thada ?[av]|th?aa?mad?th?a|neram ?aa?g|aa?lasy|mod[uia]\b|vaik[iu]|thamas|bilamb"
)
_LATE = re.compile(
    "|".join(re.escape(plain(part)) for part in _LATE_PARTS.split(","))
    + rf"|\b(?:{_LATE_IN_ENGLISH_LETTERS})"
)
# "6 baje ke baad aaungi" is a real yes, but not to 6. It has to stand right after the time, in the
# same sentence: "6 baje aaungi, uske baad bazaar jaungi" and "Theek hai, 6 baje. Baad mein baat
# karti hoon" are a yes to 6. No native speaker has checked these words yet.
_AFTER_WORDS = (  # The whole word, because "পরোটা" starts like "পরে".
    "बाद, baad, baadh, bad, badh, পরে, পর, পরেই, pore, por, બાદ, ਬਾਅਦ, ਬਾਦ, ਮਗਰੋਂ, magron, "
    "ପରେ, ପର, pare, பின், onwards"
)
_AFTER_PARTS = (  # These can go on: "அப்புறம்" and "அப்புறமா", "नंतर" and "नंतरच".
    "नंतर, nantar, nanter, naantar, ನಂತರ, ಮೇಲ, ಆದ್ಮೇಲ, ಆದಮೇಲ, ಆದ ಮೇಲ, அப்புற, அப்பற, அப்ற, பிறகு, பின்ன, மேல, "
    "తర్వాత, తరువాత, తరవాత, దాటాక, దాటిన, అయ్యాక, પછી, കഴിഞ്ഞ, ശേഷ"
)
_AFTER_IN_ENGLISH_LETTERS = (
    r"aa?da? ?mele|ap+[ua]?r[ao]m|pira[gkh]u|th?ar[au]?[vw]a+th?a|da+ta+ka|ay+a+ka"
    r"|pac+h+i|ka(?:zh|y)in[jy]|sh?esham"
)
# The rest of a word, up to a space or the end of the sentence.
_REST = r"[^\s\d.,;:!?।？…-]*"
_OCLOCK = (
    r"(?:\b(?:baje|bje|bajne|vajt|vajl|vaje|vag[ey]|gant|mani)|बजे|बजने|वाज|ಗಂಟೆ|மணி|గంట|টার|વાગ|മണി|ਵਜੇ|ଟା)"
    + _REST
)
# With a number in front, these are clear too.
_AFTER_A_NUMBER = rf"(?:{_OCLOCK}|ta(?: ?r)?\b|টা{_REST}|[ap]m\b|[ap]\.m\.(?= ke ))"
_IN_WORDS = (
    "chhe, chheh, cheh, che, saat, aath, nau, das, paanch, panch, "
    "छह, छः, छे, सात, आठ, नौ, दस, पांच, पाँच"
)
# "6 baje KE THODA baad".
_BEFORE_AFTER = (
    "ke, k, के, thoda, thode, thodi, थोड़ा, थोड़े, थोड़ी, just, hi, ही, च्या, chya, ton, to, ਤੋਂ, de, ਦੇ, "
    "একটু, ektu, ku"
)


def _words(words: str) -> str:
    return "|".join(
        re.escape(unicodedata.normalize("NFC", word).casefold()) for word in words.split(", ")
    )


_AFTER = re.compile(
    rf"(?:\d(?:[\d:.]*\d)?{_REST}(?: ?{_AFTER_A_NUMBER})?|{_OCLOCK}|(?<!\S)(?:{_words(_IN_WORDS)})(?= (?:ke|k|के) ))"
    rf"(?: (?:{_words(_BEFORE_AFTER)})(?= )){{0,2}} ?"
    rf"(?:(?:{_words(_AFTER_WORDS)})(?![\w\u0900-\u0dff])"
    rf"|(?:{_words(_AFTER_PARTS)}|{_AFTER_IN_ENGLISH_LETTERS}){_REST})"
    # "Mela" is "after" in Tamil, but a fair in Hindi: "6 baje mela hai".
    r"|\d ?(?:gant|mani)\w* mel[ae]?\b"
    r"|\b(?:after|(?<!half )(?<!quarter )past)(?: (?:about|around))?"
    r" (?:\d\S*|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)\b"
    # "I'll come at 6, after one house" is about their work before it.
    r"(?! (?:(?:or|to) \S+ )?(?:more |other )?(?:houses?|homes|flats?|jobs?|families)\b)"
)
# In Malayalam "evening" starts like "late".
_EVENING = re.compile(r"വൈകുന്നേര|വൈക[ിീ]ട്ട|\bvaik(?:u|oo)n+er|\bvaik(?:i|ee)t")


def _whole_word(text: str, found: re.Match) -> str:
    """The word as they said it, not only the part we know."""
    start = text.rfind(" ", 0, found.start() + 1) + 1
    end = text.find(" ", found.end())
    return (text[start:] if end < 0 else text[start:end]).strip("'")


def late_word(reply: str) -> str | None:
    """The first word in the reply that says they may come later than we asked."""
    text = plain(reply)
    # Same length, so we can still find the word in the reply.
    found = _LATE.search(_EVENING.sub(lambda evening: "-" * len(evening[0]), text))
    if found:
        return _whole_word(text, found)
    # Here the number and the end of a sentence count, so not in the plain text.
    said = unicodedata.normalize("NFC", re.sub("[\u200c\u200d]", "", reply)).casefold()
    after = _AFTER.search(" ".join(said.split()))
    return after[0] if after else None


def maybe_word(reply: str) -> str | None:
    """The first word in the reply that promises nothing."""
    text = plain(reply)
    # Same length, so we can still find the word in the reply.
    found = _MAYBE.search(_SOMETHING_ELSE.sub(lambda other: "-" * len(other[0]), text))
    return _whole_word(text, found) if found else None
