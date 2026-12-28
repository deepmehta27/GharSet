"""Real phone calls, with Sarvam Voice Agents. Only from the owner's own computer.

The agent asks our question in our words, listens and says goodbye. It decides nothing. What the
helper said goes through the same checks as an answer in a simulated call.
"""

import json
import logging
from dataclasses import dataclass
from datetime import datetime, timedelta
from functools import lru_cache
from typing import Annotated, Any

import httpx
from fastapi import Depends

from app.config import Settings, get_settings
from app.household import DEMO_HOME, Helper, Home
from app.task import Call, CallResult

log = logging.getLogger("gharset.phone")

URL = "https://apps.sarvam.ai/api"
SECONDS = 10

NOT_CONNECTED = {
    "no_answer": CallResult.NO_ANSWER,
    "busy": CallResult.BUSY,
    "failed": CallResult.FAILED,
}


class NotPlaced(Exception):
    """No phone rang."""


class Unsure(Exception):
    """We never heard back, so a phone may be ringing. Never try this again by ourselves."""


@dataclass(frozen=True)
class Ended:
    result: CallResult
    # Everything the helper said, in their own words. Empty if they said nothing, and None if Sarvam
    # hasn't written the call down yet.
    reply: str | None = None


class Phone:
    def __init__(self, settings: Settings, transport: httpx.AsyncBaseTransport | None = None):
        self._settings = settings
        self._transport = transport

    async def ring(self, call: Call) -> str:
        """Place one call. Returns the id we can ask about later. This is never sent twice."""
        s = self._settings
        body = {
            "app_config": {
                "app_id": s.voice_agents_agent,
                "app_version": s.voice_agents_version,
                "connection_config": {
                    "connection_id": s.voice_agents_connection,
                    "agent_phone_number": s.voice_agents_number,
                },
                "app_overrides": {
                    "initial_bot_message": call.question,
                    "initial_language_name": call.helper.language,
                },
            },
            "user_config": {"user_phone_number": s.helper_phone.get_secret_value()},
        }
        where = f"/orgs/{s.voice_agents_org}/workspaces/{s.voice_agents_workspace}/outbounds"
        try:
            async with self._client() as client:
                response = await client.post(f"{URL}/outbounds/v1{where}", json=body)
        except (httpx.ConnectError, httpx.ConnectTimeout) as error:
            log.warning("Could not reach Voice Agents: %s", type(error).__name__)
            raise NotPlaced from None
        except httpx.HTTPError as error:
            log.warning("No answer from Voice Agents: %s", type(error).__name__)
            raise Unsure from None
        if 400 <= response.status_code < 500:
            # Only the number. The answer itself can repeat the helper's phone number.
            log.warning("Voice Agents refused the call: status=%s", response.status_code)
            raise NotPlaced
        try:
            return str(response.raise_for_status().json()["attempt_id"])
        except (httpx.HTTPError, ValueError, KeyError, TypeError):
            log.warning("Voice Agents answered with status=%s", response.status_code)
            raise Unsure from None

    async def ended(self, call: Call, now: datetime) -> Ended | None:
        """How the call went. None while it is still going on, or if we can't find out right now."""
        try:
            async with self._client() as client:
                attempt = await self._attempt(client, call, now)
                status = attempt.get("connectivity_status")
                if status in NOT_CONNECTED:
                    return Ended(NOT_CONNECTED[status])
                if status != "connected" or not attempt.get("end_datetime"):
                    return None
                if attempt.get("ended_by") == "VOICEMAIL":
                    return Ended(CallResult.NO_ANSWER)
                reply = await self._words(client, attempt.get("interaction_id"))
        except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError) as error:
            log.warning("Could not ask how the call went: %s", type(error).__name__)
            return None
        return Ended(CallResult.CONNECTED, reply)

    async def check(self, now: datetime) -> int:
        """Ask for our own calls of the last hour. That is free, and it needs the right key and ids."""
        async with self._client() as client:
            page = await self._attempts(client, now - timedelta(hours=1), now)
        return page["total"]

    async def _attempt(self, client: httpx.AsyncClient, call: Call, now: datetime) -> dict:
        only = [{"field": "attempt_id", "operator": "equals", "value": call.attempt_id}]
        # Sarvam keeps an answer for a minute. `now` makes every question a new one.
        since = call.started_at - timedelta(minutes=1)
        page = await self._attempts(client, since, now, filter_conditions=json.dumps(only))
        return next((a for a in page["items"] if a["attempt_id"] == call.attempt_id), {})

    async def _attempts(
        self, client: httpx.AsyncClient, since: datetime, now: datetime, **more: str
    ) -> dict[str, Any]:
        dates = {"start_datetime": since.isoformat(), "end_datetime": now.isoformat()}
        response = await client.get(f"{self._about_calls()}/attempts", params=dates | more)
        return response.raise_for_status().json()

    async def _words(self, client: httpx.AsyncClient, interaction: str | None) -> str | None:
        if not interaction:
            return None
        try:
            response = await client.get(f"{self._about_calls()}/transcripts/{interaction}")
            messages = response.raise_for_status().json()["messages"]
        except httpx.HTTPError as error:
            # The call is over all the same.
            log.warning("Could not read what they said: %s", type(error).__name__)
            return None
        if not messages:
            return None
        said = [m["content"].strip() for m in messages if m["role"] == "user"]
        # Each time they spoke is a sentence, so "Hello" doesn't run into "6 baje aaungi".
        return " ".join(line if line[-1] in ".!?।" else f"{line}." for line in said if line)

    def _about_calls(self) -> str:
        s = self._settings
        ids = (s.voice_agents_org, s.voice_agents_workspace, s.voice_agents_agent)
        return f"{URL}/analytics/v1/{'/'.join(ids)}"

    def _client(self) -> httpx.AsyncClient:
        key = self._settings.voice_agents_key.get_secret_value()
        return httpx.AsyncClient(
            headers={"X-API-Key": key}, timeout=SECONDS, transport=self._transport
        )


def home_of(settings: Settings) -> Home:
    """In demo mode everyone is made up. Otherwise there is one real helper, and nobody else."""
    if settings.demo_mode:
        return DEMO_HOME
    helper = Helper(
        # Not the phone number, because the id is saved with every task.
        id=f"real-{settings.helper_name.casefold()}",
        household_id="real",
        name=settings.helper_name,
        role=settings.helper_role,
        language=settings.helper_language,
        backup_order=1,
        agreed_to_calls=settings.helper_agreed,
        real=True,
    )
    return Home(id="real", owner=settings.owner_name, helpers=[helper])


def get_home(settings: Annotated[Settings, Depends(get_settings)]) -> Home:
    return home_of(settings)


@lru_cache
def get_phone() -> Phone | None:
    """None in demo mode, so there nothing can ring."""
    settings = get_settings()
    return None if settings.demo_mode else Phone(settings)
