"""What the user says when GharSet asks them "Is that OK?" or "Should I call Rekha?".

A yes here books or calls someone, and a TV in the background can talk too. So no model decides: only a plain
yes counts, and only if we know all of it. Anything else changes nothing, and the user still has the
buttons.
"""

import re
from datetime import time

from app.maybe import plain
from app.meanings import YESES, says_yes_to
from app.results import RESULTS


def _phrases(text: str) -> set[str]:
    return {plain(phrase) for phrase in text.split(",")}


# "That works" and "do it". From a helper these are judged with everything else they say.
_WORKS = _phrases(
    "चलेगा, चलेगी, चल जाएगा, यह ठीक है, ये ठीक है, सही है, यह सही है, ये सही है, बढ़िया, बढ़िया है, ये बढ़िया है, "
    "मंजूर, मंज़ूर, मंजूर है, मंज़ूर है, कर दो, कर दीजिए, बुक कर दो, बुक कर दीजिए, पक्का, पक्का कर दो, "
    "chalega, chalegi, chal jayega, chal jaega, yeh theek hai, ye theek hai, sahi hai, yeh sahi hai, "
    "ye sahi hai, badhiya, badhiya hai, ye badhiya hai, manzoor, manjoor, manzoor hai, manjoor hai, "
    "kar do, kar dijiye, book kar do, book kar dijiye, pakka, pakka kar do, "
    "हे चालेल, चालतंय, करा, करून टाका, he chalel, chaltay, kara, karun taka, "
    "ಆಗುತ್ತೆ, ಆಗ್ತದೆ, ಪರವಾಗಿಲ್ಲ, ಇದು ಸರಿ, ಮಾಡಿ, aagutte, agutte, parvagilla, paravagilla, idu sari, maadi, "
    "சரியா இருக்கும், பரவாயில்ல, பரவாயில்லை, paravailla, paravaillai, sariya irukkum, "
    "పర్వాలేదు, పరవాలేదు, సరిపోతుంది, చేయండి, parvaledu, paravaledu, saripotundi, cheyandi, "
    "চলবে, করে দিন, করে দাও, cholbe, chalbe, eta thik ache, kore din, kore dao, "
    "ચાલશે, આ બરાબર છે, બરાબર છે, કરી દો, chalshe, chalse, aa barabar chhe, barabar chhe, kari do, "
    "മതി, ഇത് മതി, കുഴപ്പമില്ല, ചെയ്തോളൂ, mathi, ithu mathi, kuzhappamilla, cheytholu, "
    "ਚੱਲੇਗਾ, ਚਲੇਗਾ, ਠੀਕ, ਇਹ ਠੀਕ ਹੈ, ਕਰ ਦਿਓ, challega, eh theek hai, kar deo, "
    "ଚଳିବ, ଠିକ, ଏହା ଠିକ ଅଛି, କରିଦିଅ, chaliba, eha thik achi, karidia, "
    "works for me, that works, this works, that works for me, this works for me, "
    "perfect, great, good, done, do it, book it, go ahead, confirm, confirm it, thik, ঠিক, ઠીક"
)
# "That is correct" is a yes. "Is that correct" is a question, also if we don't hear the "?".
_WORKS |= {
    plain(f"{it} {good}")
    for it in ("that's", "that is", "this is", "it's", "it is")
    for good in _phrases("ok, okay, fine, good, great, perfect, alright, all right, right, correct")
}
# Fine next to a yes, but never one. "अच्छा" and its cousins can also mean "oh, I see". With the
# others someone is called, or thinks aloud.
_NOT_ALONE = _phrases(
    "अच्छा, accha, achha, acha, achcha, আচ্ছা, ਅੱਛਾ, ਚੰਗਾ, changa, बरं, बरे, bara, ആ, aa, ଆଜ୍ଞା, agyan, "
    "जी, हम्म, हूं, हूँ, हुम, चलो, chalo, ji, hmm, hoon, ம், ഉം, হুম, ਜੀ, please, "
    "दीदी, मैडम, मॅडम, सर, भैया, ताई, didi, madam, maam, ma'am, sir, bhaiya, tai, akka, amma"
)
# "Do call", which only answers "Should I call?". No native speaker has checked these yet.
_CALL = _phrases(
    "फोन करो, फोन कर दो, फोन कीजिए, फोन लगाओ, फोन लगा दो, कॉल करो, कॉल कर दो, कॉल कीजिए, "
    "phone karo, phone kar do, phone kijiye, phone lagao, phone laga do, call karo, call kar do, "
    "call kijiye, call lagao, fon karo, karo, kariye, करो, कीजिए, "
    "फोन करा, कॉल करा, phone kara, call kara, ಫೋನ್ ಮಾಡಿ, ಕಾಲ್ ಮಾಡಿ, phone maadi, call maadi, "
    "ஃபோன் பண்ணுங்க, கால் பண்ணுங்க, பண்ணுங்க, phone pannunga, call pannunga, "
    "ఫోన్ చేయండి, కాల్ చేయండి, phone cheyandi, call cheyandi, "
    "ফোন করুন, ফোন করো, কল করুন, phone korun, phone koro, ફોન કરો, કૉલ કરો, "
    "വിളിക്കൂ, വിളിച്ചോളൂ, vilikku, vilicholu, ਫ਼ੋਨ ਕਰੋ, ਫੋਨ ਕਰੋ, ਕਾਲ ਕਰੋ, ଫୋନ କରନ୍ତୁ, କଲ କରନ୍ତୁ, "
    "call her, call him, please call, you can call"
)
_CALL |= {phrase.replace(plain("फोन"), plain("फ़ोन")) for phrase in _CALL}
# Fine next to a yes: "haan, unko ek baar phir phone karo", "yes, call again".
_WITH_A_CALL = _phrases(
    "call, again, once more, her, him, them, unko, usko, unhe, unhein, ek baar, phir, phir se, fir se, "
    "dobara, उनको, उसको, उन्हें, एक बार, फिर, फिर से, दोबारा, tyanna, punha, parat, त्यांना, पुन्हा, परत"
)
_YES = (YESES | _WORKS) - _NOT_ALONE
_LONGEST = max(len(phrase.split()) for phrase in _YES | _CALL | _NOT_ALONE)
# The microphone could still catch the end of our own question. In Bengali and Gujarati that is
# "this is OK", word for word.
_WE_ASKED = {plain(lines.accept) for lines in RESULTS.values()}
# "6 baje", "6:30 baje" or "6টায়".
_CLOCK = re.compile(r"\d[\d:.]*\s*\S*")


def _only_yes(words: list[str], yeses: set[str], others: set[str]) -> bool:
    """Reads it phrase by phrase: we have to know all of it, and one phrase has to be a yes."""
    # Up to which word we can read it, and if there was a yes on the way.
    reached = {(0, False)}
    for start in range(len(words)):
        for yes in (True, False):
            if (start, yes) not in reached:
                continue
            for end in range(start + 1, start + 1 + _LONGEST):
                phrase = " ".join(words[start:end])
                if phrase in yeses:
                    reached.add((end, True))
                elif phrase in others:
                    reached.add((end, yes))
    return (len(words), True) in reached


def is_yes(said: str, clock: time, call_to: tuple[str, ...] = ()) -> bool:
    """A plain yes, with the time we asked about or without one: "haan chalega", "ok, 6 baje".

    If we asked "Should I call Rekha?", `call_to` has her names. Then "haan, Rekha ko phone karo" is a
    yes too, but not with the name of anybody else.
    """
    if "?" in said or plain(said) in _WE_ASKED:
        return False
    if times := _CLOCK.findall(said):
        if len(times) > 1 or not says_yes_to(f"ok {times[0]}", clock):
            return False
        said = said.replace(times[0], " ")
    yeses, others = _YES, _NOT_ALONE
    if call_to:
        names = {plain(f"{name}{to}") for name in call_to for to in ("", " ko", " को", " la", "ला")}
        yeses, others = _YES | _CALL, _NOT_ALONE | _WITH_A_CALL | names
    return _only_yes(plain(said).split(), yeses, others)
