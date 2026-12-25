"""Record the lines of the sample story again. Needed after a line or a voice was changed.
This spends about Rs 1 of credits.

    uv run python -m scripts.save_clips
"""

import asyncio
from datetime import datetime, time, timedelta

from app.demo import scripted_reply
from app.household import DEMO_HELPERS, DEMO_OWNER
from app.phrases import opening_line
from app.sarvam import get_sarvam
from app.voice import CALLER, CLIPS, CODES, HELPERS, clip_path
from app.when import now_ist


async def main() -> None:
    sarvam = get_sarvam()
    today = now_ist().date()
    six = datetime.combine(today + timedelta(days=1), time(18))
    wanted = {}
    for helper in DEMO_HELPERS[:2]:
        question = opening_line(helper.language, helper.name, DEMO_OWNER, six, today)
        reply, _ = scripted_reply(helper.id, six)
        for text, voice in [(question, CALLER[helper.language]), (reply, HELPERS[helper.id])]:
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
