"""The voices. The caller always sounds the same in one language, and every helper has their own.

The lines of the sample story are saved in `clips`, so it can be heard without a key and costs
nothing. Everything else is spoken live and kept for a while, because the same line comes back.
"""

import hashlib
from collections import OrderedDict
from pathlib import Path

from app.household import Helper
from app.limits import Limits
from app.sarvam import RUPEES_PER_CHARACTER, Sarvam

CLIPS = Path(__file__).parent / "clips"
CODES = {"Marathi": "mr-IN", "Hindi": "hi-IN", "Kannada": "kn-IN"}
CALLER = {
    "Marathi": "ishita_mr_conversational",
    "Hindi": "simran_hi_assistant",
    "Kannada": "chaitra_kn_conversation",
}
HELPERS = {
    "h1": "ritu_mr_narration",
    "h2": "roopa_hi_conversational",
    "h3": "suchitra_kn_narration",
    "h4": "rahul_hi_conversational",
}
KEEP = 50
_kept: OrderedDict[str, bytes] = OrderedDict()


def clip_path(text: str, voice: str) -> Path:
    """Named after the exact words, so a changed line can never play an old recording."""
    return CLIPS / f"{hashlib.sha256(f'{voice}\n{text}'.encode()).hexdigest()[:16]}.mp3"


async def say(sarvam: Sarvam, limits: Limits, text: str, helper: Helper, voice: str) -> bytes:
    path = clip_path(text, voice)
    if path.exists():
        return path.read_bytes()
    if path.name not in _kept:
        await limits.spend_on_voice(len(text) * RUPEES_PER_CHARACTER)
        _kept[path.name] = await sarvam.speak(text, CODES[helper.language], voice)
    _kept.move_to_end(path.name)
    while len(_kept) > KEEP:
        _kept.popitem(last=False)
    return _kept[path.name]
