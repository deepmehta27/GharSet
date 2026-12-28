"""Limits, so one visitor or one busy day can't use up the Sarvam credits.

When a limit on live requests is reached, the sample request and the scripted answers still work,
with saved answers. If we can't count, we don't ask Sarvam either.
"""

import hmac
import math
from datetime import datetime, timedelta
from ipaddress import ip_address, ip_network
from typing import Annotated

from fastapi import Depends, Request

from app.config import Settings, get_settings
from app.sarvam import SarvamError
from app.store import Store
from app.task import TaskError
from app.when import now_ist

TOO_FAST = "That was a lot at once. Please wait a minute and try again."
STILL_WORKS = "The sample request and the scripted answers still work."
VOICE_USED_UP = "Voice is used up for today. You can still type."
PHOTOS_USED_UP = "Photos are used up for today. You can still type or speak."


class LimitReached(SarvamError):
    pass


def get_store(request: Request) -> Store:
    return request.app.state.store


class Limits:
    def __init__(self, store: Store, settings: Settings, visitor: str, now: datetime) -> None:
        self._store, self._settings, self._visitor = store, settings, visitor
        self._minute, self._today = f"{now:%Y-%m-%d %H:%M}", f"{now:%Y-%m-%d}"
        self._until = now + timedelta(days=1)

    def at(self, now: datetime) -> "Limits":
        """The same visitor, a while later."""
        return Limits(self._store, self._settings, self._visitor, now)

    async def one_change(self) -> None:
        """Before anything is written."""
        name = f"change {self._minute} {self._visitor}"
        [used] = await self._store.count_uses([name], self._until)
        if used > self._settings.changes_per_minute:
            raise LimitReached(TOO_FAST)

    async def one_live_request(self) -> None:
        """Right before asking Sarvam something."""
        names = [f"live {self._minute} {self._visitor}", f"live {self._today} {self._visitor}"]
        minute, today = await self._store.count_uses(names, self._until)
        if minute > self._settings.live_per_minute:
            raise LimitReached(TOO_FAST)
        if today > self._settings.live_per_day:
            raise LimitReached(f"You have used all your live tries for today. {STILL_WORKS}")
        # Counted last, so a visitor over their own limit can't use up everyone's.
        [everyone] = await self._store.count_uses([f"live {self._today}"], self._until)
        if everyone > self._settings.live_per_day_for_everyone:
            raise LimitReached(f"GharSet has used all its live tries for today. {STILL_WORKS}")

    async def spend_on_voice(self, rupees: float) -> None:
        """Right before we speak, listen or translate. Counted in paise, rounded up."""
        paise = math.ceil(rupees * 100)
        [mine] = await self._store.count_uses(
            [f"voice {self._today} {self._visitor}"], self._until, paise
        )
        if mine > self._settings.voice_rupees_per_day * 100:
            raise LimitReached(VOICE_USED_UP)
        [everyone] = await self._store.count_uses([f"voice {self._today}"], self._until, paise)
        if everyone > self._settings.voice_rupees_per_day_for_everyone * 100:
            raise LimitReached(VOICE_USED_UP)

    async def one_photo(self) -> None:
        """Right before we read a photo."""
        [mine] = await self._store.count_uses([f"photo {self._today} {self._visitor}"], self._until)
        if mine > self._settings.photos_per_day:
            raise LimitReached(PHOTOS_USED_UP)
        [everyone] = await self._store.count_uses([f"photo {self._today}"], self._until)
        if everyone > self._settings.photos_per_day_for_everyone:
            raise LimitReached(PHOTOS_USED_UP)


async def read_short(request: Request, most: int, too_long: str) -> bytes:
    """What they sent, but we stop as soon as it is too long."""
    sent = bytearray()
    async for part in request.stream():
        sent += part
        if len(sent) > most:
            raise TaskError(too_long)
    return bytes(sent)


def fingerprint(address: str, settings: Settings) -> str:
    """A code for this visitor. Without our keys, no one can turn it back into the address."""
    try:
        ip = ip_address(address.strip())
    except ValueError:
        return "unknown"
    ip = getattr(ip, "ipv4_mapped", None) or ip
    if ip.version == 6:
        # One home gets a whole block of these, so count the block.
        ip = ip_network(f"{ip}/64", strict=False)
    secret = settings.sarvam_api_key.get_secret_value() + settings.database_url.get_secret_value()
    return hmac.new(f"visitor {secret}".encode(), str(ip).encode(), "sha256").hexdigest()[:24]


def get_limits(
    request: Request,
    store: Annotated[Store, Depends(get_store)],
    settings: Annotated[Settings, Depends(get_settings)],
    now: Annotated[datetime, Depends(now_ist)],
) -> Limits:
    # The web app tells us who is asking. That is only safe while nobody else can reach the
    # backend, so never give it a public address of its own.
    address = request.headers.get("x-visitor") or (request.client.host if request.client else "")
    return Limits(store, settings, fingerprint(address, settings), now)


async def limit_changes(limits: Annotated[Limits, Depends(get_limits)]) -> None:
    await limits.one_change()
