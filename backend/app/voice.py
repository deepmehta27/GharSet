"""The voices. The caller always sounds the same in one language, and never like a helper.

The lines of the sample story are saved in `clips`, so it can be heard without a key and costs
nothing. Everything else is spoken live and kept for a while, because the same line comes back.
"""

import hashlib
from collections import OrderedDict
from pathlib import Path

from app.household import ENGLISH, MEN, Helper
from app.limits import Limits
from app.sarvam import RUPEES_PER_CHARACTER, Sarvam

CLIPS = Path(__file__).parent / "clips"
CODES = {
    "Hindi": "hi-IN",
    "Marathi": "mr-IN",
    "Kannada": "kn-IN",
    "Tamil": "ta-IN",
    "Telugu": "te-IN",
    "Bengali": "bn-IN",
    "Gujarati": "gu-IN",
    "Malayalam": "ml-IN",
    "Punjabi": "pa-IN",
    "Odia": "od-IN",
}
# Bengali, Gujarati and Punjabi have few women's voices, so there the caller is a man.
CALLER = {
    "Hindi": "simran_hi_assistant",
    "Marathi": "ishita_mr_conversational",
    "Kannada": "chaitra_kn_conversation",
    "Tamil": "nila_ta_customer",
    "Telugu": "kavitha_te_conversation",
    "Bengali": "arnab_bn_conversation",
    "Gujarati": "bhavik_gu_conversation",
    "Malayalam": "anagha_ml_companion",
    "Punjabi": "anand_pa_customer",
    "Odia": "snigdha_or_customer",
}
# The user can also speak English. Then only the results are spoken, never a call.
RESULT_CODES = CODES | {ENGLISH: "en-IN"}
RESULT_VOICES = CALLER | {ENGLISH: "simran_en_customer"}
# The helpers: a woman and a man. A Hindi voice can speak Gujarati and Punjabi too.
HELPERS = {
    "Hindi": ("roopa_hi_conversational", "rahul_hi_conversational"),
    "Marathi": ("ritu_mr_narration", "nilesh_mr_conversation"),
    "Kannada": ("suchitra_kn_narration", "chetan_kn_conversation"),
    "Tamil": ("thenmozhi_ta_customer", "arun_ta_customer"),
    "Telugu": ("pooja_te_conversation", "srinath_te_customer"),
    "Bengali": ("roopa_bn_conversational", "bimal_bn_suspense"),
    "Gujarati": ("pooja_gu_conversational", "rahul_hi_conversational"),
    "Malayalam": ("nimisha_ml_companion", "midhun_ml_companion"),
    "Punjabi": ("ritu_hi_conversation", "jaspal_pa_banking"),
    "Odia": ("ipsita_or_customer", "manas_or_customer"),
}
# So that Sunita and her backup Rekha don't sound like one person when both speak Hindi.
SUNITA_IN_HINDI = "aarti_hi_customer"
KEEP = 50
_kept: OrderedDict[str, bytes] = OrderedDict()


def voice_of(helper: Helper) -> str:
    if (helper.id, helper.language) == ("h1", "Hindi"):
        return SUNITA_IN_HINDI
    woman, man = HELPERS[helper.language]
    return man if helper.id in MEN else woman


def clip_path(text: str, voice: str) -> Path:
    """Named after the exact words, so a changed line can never play an old recording."""
    return CLIPS / f"{hashlib.sha256(f'{voice}\n{text}'.encode()).hexdigest()[:16]}.mp3"


async def say(sarvam: Sarvam, limits: Limits, text: str, language: str, voice: str) -> bytes:
    path = clip_path(text, voice)
    if path.exists():
        return path.read_bytes()
    if path.name not in _kept:
        await limits.spend_on_voice(len(text) * RUPEES_PER_CHARACTER)
        _kept[path.name] = await sarvam.speak(text, RESULT_CODES[language], voice)
    _kept.move_to_end(path.name)
    while len(_kept) > KEEP:
        _kept.popitem(last=False)
    return _kept[path.name]
