"""Record the lines of the sample story again. Needed after a line or a voice was changed.
Sunita is saved in every language, Rekha in her own. All of it is about Rs 4 of credits, but only
what changed is recorded.

    uv run python -m scripts.save_clips
"""

import asyncio
from datetime import datetime, time, timedelta

from app.demo import scripted_reply
from app.household import DEMO_HELPERS, DEMO_OWNER
from app.phrases import opening_line
from app.sarvam import get_sarvam
from app.voice import CALLER, CLIPS, CODES, clip_path, voice_of
from app.when import now_ist


async def main() -> None:
    sarvam = get_sarvam()
    today = now_ist().date()
    six = datetime.combine(today + timedelta(days=1), time(18))
    wanted = {}
    sunita, rekha = DEMO_HELPERS[:2]
    for helper in [*(sunita.model_copy(update={"language": name}) for name in CODES), rekha]:
        question = opening_line(helper.language, helper.name, DEMO_OWNER, six, today)
        reply, _ = scripted_reply(helper, six)
        for text, voice in [(question, CALLER[helper.language]), (reply, voice_of(helper))]:
            wanted[clip_path(text, voice)] = (text, CODES[helper.language], voice)

    CLIPS.mkdir(exist_ok=True)
    for path, line in wanted.items():
        if not path.exists():
            path.write_bytes(await sarvam.speak(*line))
            print(f"Saved {path.name}: {line[0]}")
    for path in set(CLIPS.glob("*.mp3")) - set(wanted):
        path.unlink()
        print(f"Removed {path.name}, which nothing uses any more")


asyncio.run(main())
