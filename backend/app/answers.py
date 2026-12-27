"""What the user says when GharSet asks them "Is that OK?".

A yes here books someone, and a TV in the background can talk too. So no model decides: only a plain
yes counts, and only if we know every word of it. Anything else changes nothing, and the user still
has the buttons.
"""

from datetime import time

from app.maybe import plain
from app.meanings import YES_WORDS, only_yes, says_yes_to
from app.results import RESULTS


def _words(text: str) -> set[str]:
    return {word for part in text.split(",") for word in plain(part).split()}


# "That works" and "do it". From a helper these are judged with everything else they say.
_WORKS = _words(
    "चलेगा, चलेगी, चल जाएगा, यह सही है, ये बढ़िया है, मंजूर, मंज़ूर, कर दो, कर दीजिए, बुक कर दो, "
    "chalega, chalegi, chal jayega, chal jaega, yeh sahi hai, ye badhiya hai, manzoor, manjoor, "
    "kar do, kar dijiye, book kar do, pakka, पक्का, "
    "हे चालेल, चालतंय, करा, करून टाका, he chalel, chaltay, kara, karun taka, "
    "ಆಗುತ್ತೆ, ಆಗ್ತದೆ, ಪರವಾಗಿಲ್ಲ, ಇದು ಸರಿ, ಮಾಡಿ, aagutte, agutte, parvagilla, paravagilla, idu sari, maadi, "
    "சரியா இருக்கும், பரவாயில்ல, பரவாயில்லை, paravailla, paravaillai, sariya irukkum, "
    "పర్వాలేదు, పరవాలేదు, సరిపోతుంది, చేయండి, parvaledu, paravaledu, saripotundi, cheyandi, "
    "চলবে, এটা ঠিক আছে, করে দিন, করে দাও, cholbe, chalbe, eta thik ache, kore din, kore dao, "
    "ચાલશે, આ બરાબર છે, કરી દો, chalshe, chalse, aa barabar chhe, kari do, "
    "മതി, ഇത് മതി, കുഴപ്പമില്ല, ചെയ്തോളൂ, mathi, ithu mathi, kuzhappamilla, cheytholu, "
    "ਚੱਲੇਗਾ, ਚਲੇਗਾ, ਇਹ ਠੀਕ ਹੈ, ਕਰ ਦਿਓ, challega, eh theek hai, kar deo, "
    "ଚଳିବ, ଏହା ଠିକ ଅଛି, କରିଦିଅ, chaliba, eha thik achi, karidia, "
    "that works, works for me, that is fine, that's fine, it's ok, that's ok, perfect, great, good, "
    "done, do it, book it, go ahead, please, confirm, confirmed, correct"
)
# Not enough by themselves: someone is called, thinks aloud, or only half a sentence was heard.
_NOT_ALONE = _words(
    "दीदी, मैडम, मॅडम, सर, भैया, ताई, जी, हम्म, हूं, हूँ, हुम, चलो, chalo, didi, madam, maam, ma'am, sir, bhaiya, "
    "tai, akka, amma, ji, hmm, ம், ഉം, হুম, ਜੀ, "
    "यह, ये, दो, जाएगा, हे, yeh, ye, do, jayega, jaega, he, சரியா, sariya, ಇದು, idu, এটা, eta, আ, આ, aa, છે, che, chhe, "
    "ഇത്, ithu, ਇਹ, eh, ଏହା, eha, है, हाई, hai, ahe, aahe, आहे, ਹੈ, আছে, ache, achhe, acche, ଅଛି, "
    "achi, achhi, that, this, is, it, it's, that's, for, me, please, go, all"
)
# The microphone could still catch the end of our own question. In Bengali and Gujarati that is
# "this is OK", word for word.
_WE_ASKED = {plain(lines.accept) for lines in RESULTS.values()}


def is_yes(said: str, clock: time) -> bool:
    """A plain yes, with the time we asked about or without one: "haan chalega", "ok, 6 baje"."""
    if "?" in said or plain(said) in _WE_ASKED:
        return False
    words = ["ok" if plain(word) in _WORKS - _NOT_ALONE else word for word in said.split()]
    # The small words of our own phrases, like the "it" in "book it", are fine next to a real yes.
    rest = [word for word in words if plain(word) not in _NOT_ALONE]
    if not any(plain(word) in YES_WORDS for word in rest):
        return False
    text = " ".join(rest)
    return says_yes_to(text, clock) if any(sign.isdigit() for sign in text) else only_yes(text)
