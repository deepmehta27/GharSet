"""Are the settings for real calls right? This is free and rings nobody.

    uv run python -m scripts.check_phone

It can't check the connection id or the rented number. Only a real call shows if those are right.
"""

import asyncio

import httpx

from app.config import WrongSettings, get_settings
from app.phone import Phone
from app.when import now_ist


async def main() -> None:
    settings = get_settings()
    if settings.demo_mode:
        return print("DEMO_MODE is on, so no phone can ring. Set DEMO_MODE=false for real calls.")
    try:
        settings.check_real_calls()
        await Phone(settings).check(now_ist())
    except WrongSettings as error:
        return print(error)
    except httpx.HTTPStatusError as error:
        status = error.response.status_code
        hint = "Is VOICE_AGENTS_KEY right?" if status in (401, 403) else "Are the three ids right?"
        return print(f"Sarvam said no (status {status}). {hint}")
    except httpx.HTTPError as error:
        return print(f"I can't reach Sarvam ({type(error).__name__}). Check your internet.")
    agreed = "" if settings.helper_agreed else " Ask them first, then set HELPER_AGREED=true."
    print(f"The key and the ids work. The only one I can call is {settings.helper_name}.{agreed}")


if __name__ == "__main__":
    asyncio.run(main())
