"""What some short answers mean, written by us.

Most are the vague answers this app is about, and a translation can turn them into something else: Mayura
read "हो, बघते" ("yes, I'll see") as "Yes, I will". Everything else is still translated by Mayura.
"""

import re
import unicodedata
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


# How people pick up a phone. "Hello? Haan haan." is still no more than "haan haan".
_PICKING_UP = (
    "hello, helo, hallo, halo, hullo, hi, hey, boliye, bolo, boliyega, kahiye, "
    "namaste, namaskar, namaskaram, vanakkam, sat sri akal, kaun, "
    "हेलो, हैलो, हॅलो, हलो, बोलिए, बोलिये, बोलो, बोला, कहिए, कहिये, नमस्ते, नमस्कार, कौन, "
    "ಹಲೋ, ನಮಸ್ಕಾರ, ಹೇಳಿ, ஹலோ, வணக்கம், சொல்லுங்க, హలో, నమస్కారం, నమస్తే, చెప్పండి, "
    "হ্যালো, নমস্কার, বলুন, હેલો, હલો, નમસ્તે, બોલો, ഹലോ, നമസ്കാരം, പറയൂ, "
    "ਹੈਲੋ, ਸਤ ਸ੍ਰੀ ਅਕਾਲ, ਬੋਲੋ, ହେଲୋ, ହ୍ୟାଲୋ, ନମସ୍କାର, କୁହନ୍ତୁ, "
    "heli, sollunga, cheppandi, bolun, parayu, kuhantu"
)
_NO_ANSWER_YET = YES_WORDS | set(plain(_PICKING_UP).split())


def only_yes(reply: str) -> bool:
    """A bare "haan" or "haan haan ji". People say it to be polite, so it never counts alone."""
    return all(word in _NO_ANSWER_YET for word in plain(reply).split())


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
# These say it alone too: "haan, pakka".
_FOR_SURE = (
    "पक्का, जरूर, ज़रूर, pakka, zaroor, zarur, jarur, नक्की, nakki, ಖಂಡಿತ, khandita, "
    "கண்டிப்பா, kandippa, తప్పకుండా, tappakunda, নিশ্চয়ই, ચોક્કસ, chokkas, ਪੱਕਾ, ନିଶ୍ଚୟ, "
    "for sure, definitely"
)
# "I can come". Good for another time that they offer, but not for a yes to ours.
_CAN_COME = (
    "aa sakti hoon, aa sakti hu, aa sakti hun, aa sakta hoon, aa sakta hu, aa sakta hun, "
    "aa paungi, aa paunga, आ सकती हूं, आ सकती हूँ, आ सकता हूं, आ सकता हूँ, आ पाऊंगी, आ पाऊँगी, "
    "आ पाऊंगा, आ पाऊँगा, yeu shakte, yeu shakto, येऊ शकते, येऊ शकतो"
)
# "Will 8 do?" and "Shall I come at 8?" An offer too, but they still wait for an answer.
_PROPOSAL = (
    "chalega, chalegi, chalel, chalel ka, aaun, aau, aa jaun, aa jau, yeu, yeu ka, "
    "चलेगा, चलेगी, चालेल, चालेल का, आऊं, आऊँ, आ जाऊं, आ जाऊँ, येऊ, येऊ का"
)
_NOT_WORDS = (
    "nahi, nahin, nahee, nai, na, not, no, never, nako, नहीं, नही, ना, नाही, नको, "
    "না, নেই, નહીં, નહિ, નહી, ਨਹੀਂ, ਨਾ, ନାହିଁ, ନାହି, ಇಲ್ಲ, இல்ல, இல்லை, లేదు, ഇല്ല"
)
_NOT = {plain(word) for word in _NOT_WORDS.split(",")}
# "8 baje ke baad" is not 8.
_AROUND_IT = {"baad", "pehle", "pahle", "nantar", plain("बाद"), plain("पहले"), plain("नंतर")}
# "Will you come", which only the caller would ask.
_WILL_YOU_WORDS = (
    "jaogi, jaoge, aaogi, aaoge, aogi, aoge, paogi, paoge, "
    "जाओगी, जाओगे, आओगी, आओगे, पाओगी, पाओगे, yeshil, येशील"
)
_WILL_YOU = {plain(word) for word in _WILL_YOU_WORDS.split(",")}
# Not at the dots in "6.30", "6 p.m." and "6 baje... aa jaogi?".
_SENTENCE_END = re.compile(
    r"(?<=[!?।？])(?![.!?।？])|(?<=\.)(?<!\.\.)(?<!\b[apmAPM]\.)(?![.!?।？\d])"
)


def _any_of(words: str) -> str:
    return "|".join(re.escape(plain(word)) for word in words.split(","))


_ADDRESS = f"(?: (?:{'|'.join(re.escape(word) for word in sorted(YES_WORDS))}))*"
_NA = "(?:na|naa|ना|न)"
# At the end, "chalega na?" is "that works, right?" and not a no.
_PROPOSES = f"(?:{_any_of(_PROPOSAL)})(?: {_NA}(?={_ADDRESS}$))?"
# "Na 6 baje, na 8 baje chalega" is a no to both.
_NEITHER = re.compile(f"(?:^| ){_NA} (?:.* )?{_NA} (?:{_any_of(_AT)})(?: |$)")
_AN_OFFER = re.compile(rf"(?:^|(?<= ))(?:{_any_of(f'{_PROMISE}, {_CAN_COME}')}|{_PROPOSES})(?= |$)")
_SAYS_SO = re.compile(rf"(?:^|(?<= ))(?:{_any_of(f'{_PROMISE_EN}, {_FOR_SURE}')})(?= |$)")
_ENDS_IN_A_PROMISE = re.compile(rf"(?:^| )(?:{_any_of(_PROMISE + ', ' + _CAN_COME)})$")
_ENDS_IN_A_PROPOSAL = re.compile(rf"(?:^| ){_PROPOSES}$")
# Between the time and what they say about it: "8" "vajta" "nakki" "yete". Also "8 tak" and "8 la".
_BETWEEN = f"(?:(?:{_any_of(_AT)}|{_any_of(_WITH_A_PROMISE)}|tak|तक|ko|को|la|ला|paryant|पर्यंत) )*"
_NEXT_IS_A_PROMISE = re.compile(rf"{_BETWEEN}(?:{_any_of(_PROMISE + ', ' + _CAN_COME)})(?: |$)")
_NEXT_IS_A_PROPOSAL = re.compile(rf"{_BETWEEN}{_PROPOSES}(?: |$)")
# "I'll come at 6, OK?" is still a yes. "Is 6 OK?" isn't, so there has to be a promise before it.
_OK = (
    "(?:"
    + _any_of(
        "theek hai, thik hai, ठीक है, ठीक, ok, okay, ओके, chalega, चलेगा, "
        "theek ahe, theek aahe, thik ahe, thik aahe, ठीक आहे, chalel, चालेल, "
        "ਠੀਕ ਹੈ, ঠিক আছে, ઠીક છે, ଠିକ ଅଛି"
    )
    + r")(?: (?:na|naa|ना|न))?"
)
_OK_WITH_YOU = re.compile(
    rf"(?:(?:.* )?(?:{_any_of(_PROMISE)})|(?:.* )?(?:{_any_of(_PROMISE_EN)})(?: .*)?) {_OK}"
)
_ENDS_IN_OK = re.compile(rf"(?:^| ){_OK}{_ADDRESS}$")


def asks_back(reply: str) -> bool:
    """ "Haan, 6 baje aa jaogi?" asks about the time. "Haan, kyun nahi? 6 baje aaungi" does not.

    It counts if the last sentence with a time in it is a question, or if no sentence has a time,
    the last one is. "Kal 6 baje. Aa jaogi kya?" always counts, because it asks if you will come. And
    "6 baje? Haan, aa jaungi" doesn't, because they answer it themselves.
    """
    sentences = _sentences(reply)
    timed = [part for part in sentences if _has_time(part)]
    last = (timed or sentences or [""])[-1]
    if any(_is_question(part) and _WILL_YOU & set(plain(part).split()) for part in sentences):
        return True
    if not _is_question(last) or _OK_WITH_YOU.fullmatch(plain(last)):
        return False
    after = sentences[sentences.index(last) + 1 :]
    return not any(not _is_question(part) and _promises(plain(part)) for part in after)


def waits_for_an_answer(reply: str) -> bool:
    """ "Will 8 do?", "Can I come at 8?" and "I'll come at 8, OK?" They don't know yet if 8 is fine.

    For the time we asked for that doesn't matter, but another time is only fixed when they know.
    """
    last = (_sentences(reply) or [""])[-1]
    words = plain(last)
    asked = _ENDS_IN_A_PROPOSAL.search(words)
    if asked and not _NOT & set(words[: asked.start()].split()[-1:]):
        return True
    if _has_time(last) and {"kya", "क्या"} & set(words.split()):
        return True
    return asks_back(reply) or bool(_is_question(last) and _ENDS_IN_OK.search(words))


def _sentences(reply: str) -> list[str]:
    sentences = [part.strip(" \"'”") for part in _SENTENCE_END.split(reply)]
    return [part for part in sentences if any(letter.isalnum() for letter in part)]


def _has_time(sentence: str) -> bool:
    return bool(re.search(r"\d", sentence) or _AT_WORDS & set(plain(sentence).split()))


def _is_question(sentence: str) -> bool:
    return sentence.rstrip("!.।… ").endswith(("?", "？"))


def _promises(words: str) -> bool:
    """It ends in "I'll come", with no "not" anywhere."""
    return bool(_ENDS_IN_A_PROMISE.search(words)) and not _NOT & set(words.split())


def may_offer(reply: str) -> bool:
    """There is an "I'll come" or "will that do?" in it without a "not" next to it. So a no may be only to our time."""
    return _finds(_AN_OFFER, reply)


def says_they_come(reply: str) -> bool:
    """There is an "I'll come", "that works" or "for sure" in it, without a "not" next to it."""
    return may_offer(reply) or _finds(_SAYS_SO, reply)


def _finds(what: re.Pattern, reply: str) -> bool:
    """`what` is in it, without a "not" next to it."""
    words = plain(reply)
    return any(
        not _NOT & {*words[: found.start()].split()[-1:], *words[found.end() :].split()[:1]}
        for found in what.finditer(words)
    )


def promised_at(reply: str, words: list[str]) -> bool:
    """ "I'll come" stands right after the day or time in `words`, the ones the model quoted.

    So "8 vajta yete" is an offer, but "8 baje gaon jaana hai, nahi aaungi" and "8টায় আসব না" are not.
    """
    return _says_at(reply, words, _ENDS_IN_A_PROMISE, _NEXT_IS_A_PROMISE)


def proposed_at(reply: str, words: list[str]) -> bool:
    """The same for "8 baje chalega?" They would come, if the user wants it."""
    return _says_at(reply, words, _ENDS_IN_A_PROPOSAL, _NEXT_IS_A_PROPOSAL)


def _says_at(reply: str, words: list[str], ends: re.Pattern, follows: re.Pattern) -> bool:
    quote, after = _around(reply, words)
    if _NEITHER.search(plain(reply)):
        return False
    # Sometimes the model quotes all of "8 baje chalega", and sometimes only "8 baje".
    if inside := ends.search(quote):
        between = quote[: inside.start()].split()
        after = (
            re.sub(f"^{_NA}(?={_ADDRESS}$)", "", after) if ends is _ENDS_IN_A_PROPOSAL else after
        )
        return not (_NOT & {*between[-1:], *after.split()} or _AROUND_IT & set(between))
    found = follows.match(after)
    return bool(quote and found) and not _NOT & set(after[found.end() :].split())


def _around(reply: str, words: list[str]) -> tuple[str, str]:
    """The last of the quoted words, and everything after them. Without the digits."""
    said = unicodedata.normalize("NFC", reply).casefold()
    quotes = [unicodedata.normalize("NFC", quote).casefold().strip() for quote in words]
    found = [(said.rfind(quote) + len(quote), quote) for quote in quotes if quote and quote in said]
    if not found:
        return "", ""
    end, quote = max(found)
    # "8" alone has no letters, but it is still a quote.
    return plain(quote) or quote, plain(said[end:])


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


# "Kya 8 baje aapko chalega, bhabhi?" and "6 baje nahi ho payega". None of these is a condition.
_ASKING = (
    "kya, ka, kay, aapko, bhabhi, क्या, का, काय, आपको, भाभी, "
    "payega, paayega, hoga, पाएगा, पायेगा, होगा"
)
_WORDS_WE_KNOW = YES_WORDS | {
    word
    for words in (_PROMISE, _CAN_COME, _WITH_A_PROMISE, _AT, _NOT_WORDS, _ASKING)
    for word in plain(words).split()
}
_ONLY_A_PROPOSAL = re.compile(
    rf"{_BETWEEN}(?:(?:aapko|आपको) )?{_PROPOSES}"
    + f"(?: (?:{_any_of(_ASKING)}|{'|'.join(re.escape(word) for word in sorted(YES_WORDS))}))*"
)


_ONLY_A_PROMISE = re.compile(rf"{_BETWEEN}(?:{_any_of(_PROMISE + ', ' + _CAN_COME)}){_ADDRESS}")


def proposed_time(reply: str) -> tuple[int, int] | None:
    """The 7 in "6 baje nahi. 7 baje chalega?", if there is nothing else in the reply.

    Again only if we know every word, so never for "saadhe 7", "subah 7 baje", "7 baje ke baad" or
    "7 baje chalega agar bus mili".
    """
    return _last_time(reply, _ONLY_A_PROPOSAL)


def promised_time(reply: str) -> tuple[int, int] | None:
    """The same for the 8 in "6 nahi, 8 baje aaungi"."""
    return _last_time(reply, _ONLY_A_PROMISE)


def _last_time(reply: str, follows: re.Pattern) -> tuple[int, int] | None:
    numbers = list(re.finditer(r"(\d+)(?:[:.](\d\d))?", reply))
    if not numbers or any(sign in reply for sign in "½¼¾+/") or _NEITHER.search(plain(reply)):
        return None
    number = numbers[-1]
    hour, minute = int(number[1]), int(number[2] or 0)
    # "6 baje nahi, 7" has a "no" before the 7, and "6-7 baje" doesn't.
    since = plain(reply[numbers[-2].end() if len(numbers) > 1 else 0 : number.start()]).split()
    if hour > 23 or minute > 59 or (len(numbers) > 1 and not _NOT & set(since)):
        return None
    known = set(plain(reply[: number.start()]).split()) <= _WORDS_WE_KNOW
    alone = follows.fullmatch(plain(reply[number.end() :]))
    return (hour, minute) if known and alone else None


# "6 nahi, 7 vajta yete". Mayura read this one as "6, not 7".
_CLOCK = r"(\d{1,2}(?::\d\d)?)"
# And "7 नाही 8 वाजता येते" as "It's 7 PM".
_OFFER = re.compile(
    rf"{_CLOCK} ?(?:(?:vajta|baje|वाजता|बजे) )?(?:nahi|nahin|नाही|नहीं),? "
    rf"{_CLOCK} ?(?:vajta|baje|वाजता|बजे) (?:nakki |pakka |नक्की |पक्का )?"
    r"(?:yete|yeto|yein|aaungi|aaunga|aa jaungi|aa jaunga|येते|येतो|येईन|"
    r"आऊंगी|आऊँगी|आऊंगा|आऊँगा|आ जाऊंगी|आ जाऊँगी|आ जाऊंगा|आ जाऊँगा)[.।!]?"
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


def _clock(said: str) -> str:
    """Also turns "६" into "6"."""
    return ":".join(f"{int(part):0{size}}" for part, size in zip(said.split(":"), (1, 2)))


def our_meaning(reply: str, language: str = "en") -> str | None:
    """In English, or in Hindi with "hi"."""
    hindi = language == "hi"
    if offer := _OFFER.fullmatch(reply.strip().casefold()):
        first, second = _clock(offer[1]), _clock(offer[2])
        if hindi:
            return f"{first} बजे नहीं, {second} बजे आना हो जाएगा।"
        return f"Not at {first}. I'll come at {second}."
    if yes := _MARATHI_YES.fullmatch(reply.strip().casefold()):
        clock = _clock(yes[1])
        if yes["works"]:
            return f"हां, {clock} बजे चलेगा।" if hindi else f"Yes, {clock} works for me."
        if hindi:
            return f"हां, {'हो सका तो ' if yes['if'] else ''}{clock} बजे आना हो जाएगा।"
        return f"Yes, I'll come at {clock}{' if I can manage' if yes['if'] else ''}."
    if works := _HINDI_WORKS.fullmatch(reply.strip().casefold()):
        return f"{works[1]} बजे चलेगा।" if hindi else f"{works[1]} works for me."
    known = _KNOWN.get(plain(reply))
    return known[language] if known else None
