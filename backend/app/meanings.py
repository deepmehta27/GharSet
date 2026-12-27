"""What some short answers mean, written by us.

Most are the vague answers this app is about, and a translation can turn them into something else: Mayura
read "हो, बघते" ("yes, I'll see") as "Yes, I will". Everything else is still translated by Mayura.
"""

import re
from dataclasses import dataclass
from datetime import time

from app.maybe import plain


@dataclass(frozen=True)
class Vague:
    yes: str
    yes_en: str
    see: str
    see_en: str

    @property
    def yes_hi(self) -> str:
        return "ठीक है" if self.yes_en == "OK" else "हां"

    @property
    def see_hi(self) -> str:
        return "देखना पड़ेगा" if self.see_en == "I'll see" else "देखते हैं"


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


def _known() -> dict[str, dict[str, str]]:
    known = {}
    for vague in VAGUE:
        yeses = [plain(word) for word in vague.yes.split(",")]
        sees = [plain(word) for word in vague.see.split(",")]
        for see in sees:
            first = f"{vague.see_en[0].upper()}{vague.see_en[1:]}."
            known.setdefault(see, {"en": first, "hi": f"{vague.see_hi}।"})
            for yes in yeses:
                both = {"en": f"{vague.yes_en}, {vague.see_en}."}
                known.setdefault(f"{yes} {see}", both | {"hi": f"{vague.yes_hi}, {vague.see_hi}।"})
        for yes in yeses:
            twice = {"en": f"{vague.yes_en}, {_again(vague.yes_en)}."}
            known.setdefault(f"{yes} {yes}", twice | {"hi": f"{vague.yes_hi}, {vague.yes_hi}।"})
    return known


_KNOWN = _known()
# More ways to say no more than "yes", with "didi" or "madam" or without.
_MORE_YESES = (
    "yes, yeah, yep, ok, okay, sure, fine, alright, all right, hmm, "
    "हा, हांजी, हाँजी, हूं, हूँ, हम्म, अच्छा, ठीक, ओके, बिल्कुल, बिलकुल, "
    "han, hanji, haanji, haji, accha, achha, acha, achcha, theek, thik hai, bilkul, "
    "होय, ठीक आहे, बरं, बरे, चालेल, hoy, hoya, theek ahe, theek aahe, thik ahe, thik aahe, bara, chalel, "
    "ಸರಿ, ಆಯ್ತು, ಓಕೆ, ಹಾ, ಹಾಂ, sari, aytu, aythu, ayitu, howdu, haudu, "
    "ஆமா, ஆமாம், சரிங்க, ஓகே, ம், aama, aamaa, aamam, ama, amam, saringa, seri, "
    "అవును, అలాగే, ఓకే, హా, సరేనండి, avunu, alage, alaage, sarenandi, "
    "হ্যা, হুম, ঠিক আছে, ওকে, hya, thik ache, thik achhe, thik acche, "
    "હાજી, સારું, ઠીક છે, બરાબર, ઓકે, saru, saaru, thik che, thik chhe, barabar, "
    "അതെ, ഉം, ഓക്കെ, ഓകെ, ഓക്കേ, athe, shari, "
    "ਹਾਂਜੀ, ਜੀ, ਠੀਕ ਹੈ, ਅੱਛਾ, ਚੰਗਾ, ਓਕੇ, changa, "
    "ଠିକ ଅଛି, ହଉ, ଆଜ୍ଞା, ଓକେ, hau, thik achi, thik achhi, agyan, "
    "दीदी, मैडम, मॅडम, सर, भैया, ताई, didi, madam, maam, ma'am, sir, bhaiya, tai, akka, amma"
)
YESES = {
    plain(yes)
    for yeses in [_MORE_YESES, *(vague.yes for vague in VAGUE)]
    for yes in yeses.split(",")
}
YES_WORDS = {word for yes in YESES for word in yes.split()}


def only_yes(reply: str) -> bool:
    """A bare "haan" or "haan haan ji". People say it to be polite, so it never counts alone."""
    return all(word in YES_WORDS for word in plain(reply).split())


# What comes right after the number in "6 baje".
_AT = (
    "बजे, वाजता, ಗಂಟೆಗೆ, மணிக்கு, గంటలకు, টায়, વાગ્યે, વાગે, മണിക്ക്, ਵਜੇ, ଟାରେ, "
    "baje, vajta, vaajta, vage, vaje, gantege, manikku, maniku, gantalaku, tay, vagye, tare, o'clock"
)
# "I'll come" and "that works for me". Nothing here may change the day or the time.
_PROMISE = (
    "आऊंगी, आऊँगी, आऊंगा, आऊँगा, आ जाऊंगी, आ जाऊँगी, आ जाऊंगा, आ जाऊँगा, "
    "पहुंच जाऊंगी, पहुँच जाऊँगी, पहुंच जाऊंगा, पहुँच जाऊँगा, "
    "aaungi, aaunga, aungi, aunga, aa jaungi, aa jaunga, aajaungi, aajaunga, "
    "pahunch jaungi, pahunch jaunga, "
    "येते, येतो, येईन, जमेल, yete, yeto, yein, jamel, "
    "ಬರ್ತೀನಿ, ಬರುತ್ತೇನೆ, bartini, barteeni, "
    "வரேன், வருவேன், வந்துடுறேன், varen, varuven, "
    "వస్తాను, vastanu, vasthanu, "
    "আসব, আসবো, চলে আসব, asbo, ashbo, chole asbo, chole ashbo, "
    "આવીશ, આવી જઈશ, aavish, avish, aavi jaish, avi jaish, "
    "വരാം, എത്തിക്കോളാം, varam, varaam, "
    "ਆਵਾਂਗੀ, ਆਵਾਂਗਾ, ਆ ਜਾਵਾਂਗੀ, ਆ ਜਾਵਾਂਗਾ, aavangi, aavanga, aa javangi, aa javanga, "
    "ଆସିବି, ଆସିଯିବି, asibi, aasibi"
)
_PROMISE_EN = "i'll come, i will come, i can come, i'll be there, i will be there"
# "Me" and "for sure", which can stand next to a promise.
_WITH_A_PROMISE = (
    "पक्का, जरूर, ज़रूर, मैं, pakka, zaroor, zarur, jarur, main, नक्की, मी, मला, nakki, mi, mala, "
    "ಖಂಡಿತ, ನಾನು, khandita, naanu, கண்டிப்பா, நான், kandippa, naan, "
    "తప్పకుండా, నేను, అండీ, అండి, tappakunda, nenu, andi, নিশ্চয়ই, আমি, ami, ચોક્કસ, હું, chokkas, "
    "ഞാൻ, njan, ਪੱਕਾ, ਮੈਂ, ନିଶ୍ଚୟ, ମୁଁ, for sure, definitely"
)
_COMING = f"{_PROMISE}, {_PROMISE_EN}, {_WITH_A_PROMISE}"
_AT_WORDS = {plain(word) for word in _AT.split(",")}
# Not at the dots in "6.30", "6 p.m." and "6 baje... aa jaogi?".
_SENTENCE_END = re.compile(
    r"(?<=[!?।？])(?![.!?।？])|(?<=\.)(?<!\.\.)(?<!\b[apmAPM]\.)(?![.!?।？\d])"
)


def _any_of(words: str) -> str:
    return "|".join(re.escape(plain(word)) for word in words.split(","))


# "I'll come at 6, OK?" is still a yes. "Is 6 OK?" isn't, so there has to be a promise before it.
_OK_WITH_YOU = re.compile(
    rf"(?:(?:.* )?(?:{_any_of(_PROMISE)})|(?:.* )?(?:{_any_of(_PROMISE_EN)})(?: .*)?) (?:"
    + _any_of(
        "theek hai, thik hai, ठीक है, ठीक, ok, okay, ओके, chalega, चलेगा, "
        "theek ahe, theek aahe, thik ahe, thik aahe, ठीक आहे, chalel, चालेल, "
        "ਠੀਕ ਹੈ, ঠিক আছে, ઠીક છે, ଠିକ ଅଛି"
    )
    + r")(?: (?:na|naa|ना|न))?"
)


def asks_back(reply: str) -> bool:
    """ "Haan, 6 baje aa jaogi?" asks about the time. "Haan, kyun nahi? 6 baje aaungi" does not.

    It counts if the last sentence with a time in it is a question, or if no sentence has a time,
    the last one is.
    """
    sentences = [part.strip(" \"'”") for part in _SENTENCE_END.split(reply)]
    sentences = [part for part in sentences if any(letter.isalnum() for letter in part)]
    timed = [
        part for part in sentences if re.search(r"\d", part) or _AT_WORDS & set(plain(part).split())
    ]
    last = (timed or sentences or [""])[-1]
    question = last.rstrip("!.।… ").endswith(("?", "？"))
    return question and not _OK_WITH_YOU.fullmatch(plain(last))


def _one_of(words: set[str]) -> str:
    # Up to a space, because \b sees an end inside many Indian words.
    return f"(?:{'|'.join(re.escape(word) for word in sorted(words))})(?: |$)"


_WE_KNOW = f"(?:{_one_of(YES_WORDS | {plain(word) for word in _COMING.split(',')})})*"
_BEFORE = re.compile(_WE_KNOW)
_AFTER = re.compile(_one_of({plain(word) for word in _AT.split(",")}) + _WE_KNOW)


def says_yes_to(reply: str, asked: time) -> bool:
    """A reply like "ho, 6 vajta jamel", to exactly the time we asked for.

    sarvam-105b sometimes overlooks a time that is there. Then we read it here, but only if we know
    every word: "subah 6 baje", "6 baje ke baad" or "6 baje nahi" must never pass for a yes to 6 PM.
    """
    numbers = list(re.finditer(r"(\d+)(?:[:.](\d+))?", reply))
    # "6 baje aaungi?" is a question, and "6½ baje" is another time.
    if len(numbers) != 1 or any(sign in reply for sign in "?½¼¾+/"):
        return False
    number = numbers[0]
    hour, minute = int(number[1]), int(number[2] or 0)
    same_hour = hour == asked.hour or (1 <= hour <= 12 and hour % 12 == asked.hour % 12)
    if not same_hour or minute != asked.minute:
        return False
    before, after = plain(reply[: number.start()]), plain(reply[number.end() :])
    # "6 baje" and nothing else is not a promise.
    return bool(_BEFORE.fullmatch(before) and _AFTER.fullmatch(after) and (before or " " in after))


# "6 nahi, 7 vajta yete". Mayura read this one as "6, not 7".
_CLOCK = r"(\d{1,2}(?::\d\d)?)"
_OFFER = re.compile(
    rf"{_CLOCK} nahi,? {_CLOCK} (?:vajta|baje) (?:nakki |pakka )?"
    r"(?:yete|yeto|yein|aaungi|aaunga)[.!]?"
)
# "Ho, 6 vajta jamel". Mayura read it as "Got on at 6 AM", and "yete" as "it will arrive". In "jamla
# tar yete" it lost the "if", right next to our "it was only a maybe". And "chalel" was "I'll go".
_MARATHI_YES = re.compile(
    rf"(?:(?:ho|hoy|हो|होय|madam|sir|tai|didi|मॅडम|मैडम|सर|ताई|दीदी),? )*(?:(?:mala|मला) )?{_CLOCK} ?(?:vajta|vage|vaje|वाजता) (?:nakki |नक्की )?"
    r"(?:(?P<works>jamel|chalel|जमेल|चालेल)(?: mala| मला)?|(?P<if>jamla tar |जमलं तर )?(?:yete|yeto|yein|येते|येतो|येईन))"
    r"[।.!]?"
)
# "हाँ भाभी, मुझे 7 बजे चलेगा". Mayura read it as "I will leave at 7".
_HINDI_WORKS = re.compile(
    rf"(?:(?:haan|ji|bhabhi|didi|madam|sir|हाँ|हां|जी|भाभी|दीदी|मैडम|सर|ये|है)[,।]? +)*(?:(?:mujhe|मुझे) )?"
    rf"{_CLOCK} ?(?:baje|बजे) (?:chalega|chalegi|चलेगा|चलेगी)[।.!]?"
)


def our_meaning(reply: str, language: str = "en") -> str | None:
    """In English, or in Hindi with "hi"."""
    hindi = language == "hi"
    if offer := _OFFER.fullmatch(reply.strip().casefold()):
        if hindi:
            return f"{offer[1]} बजे नहीं, {offer[2]} बजे आना हो जाएगा।"
        return f"Not at {offer[1]}. I'll come at {offer[2]}."
    if yes := _MARATHI_YES.fullmatch(reply.strip().casefold()):
        clock = ":".join(f"{int(part):0{size}}" for part, size in zip(yes[1].split(":"), (1, 2)))
        if yes["works"]:
            return f"हां, {clock} बजे चलेगा।" if hindi else f"Yes, {clock} works for me."
        if hindi:
            return f"हां, {'हो सका तो ' if yes['if'] else ''}{clock} बजे आना हो जाएगा।"
        return f"Yes, I'll come at {clock}{' if I can manage' if yes['if'] else ''}."
    if works := _HINDI_WORKS.fullmatch(reply.strip().casefold()):
        return f"{works[1]} बजे चलेगा।" if hindi else f"{works[1]} works for me."
    known = _KNOWN.get(plain(reply))
    return known[language] if known else None
