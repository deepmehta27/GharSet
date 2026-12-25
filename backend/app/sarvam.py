"""The only place that talks to Sarvam's model APIs."""

import json
import logging
from functools import lru_cache
from typing import Any

import httpx
from sarvamai import AsyncSarvamAI
from sarvamai.core.api_error import ApiError

from app.config import get_settings

log = logging.getLogger("gharset.sarvam")

CHAT_MODEL = "sarvam-105b"
DECISION_MODEL = "sarvam-prism"

# Rupees per 1 million tokens, from docs.sarvam.ai pricing on 25 Dec 2026.
RATES = {CHAT_MODEL: (10.0, 25.0), DECISION_MODEL: (4.0, 0.0)}

# One retry at most, so a bad moment never turns into a loop of paid calls.
REQUEST_OPTIONS = {"max_retries": 1, "timeout_in_seconds": 30}


class SarvamError(Exception):
    """Sarvam could not answer. The message is safe to show on screen."""


class Sarvam:
    def __init__(self, client: Any | None):
        self._client = client
        self.requests = 0
        self.rupees = 0.0

    def _need_key(self) -> None:
        if self._client is None:
            raise SarvamError("No Sarvam API key is set on the server.")

    def _log_cost(self, model: str, usage: Any, input_field: str, output_field: str) -> None:
        tokens_in = getattr(usage, input_field, 0) or 0
        tokens_out = getattr(usage, output_field, 0) or 0
        rate_in, rate_out = RATES[model]
        cost = (tokens_in * rate_in + tokens_out * rate_out) / 1_000_000
        self.requests += 1
        self.rupees += cost
        log.info("%s in=%s out=%s cost=Rs %.5f", model, tokens_in, tokens_out, cost)

    async def extract(self, name: str, system: str, user: str, schema: dict) -> dict:
        """Ask sarvam-105b for JSON that follows the schema."""
        self._need_key()
        try:
            response = await self._client.chat.completions_v2(
                model=CHAT_MODEL,
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
                temperature=0,
                max_tokens=2000,
                response_format={
                    "type": "json_schema",
                    "json_schema": {"name": name, "strict": True, "schema": schema},
                },
                request_options=REQUEST_OPTIONS,
            )
        except (ApiError, httpx.HTTPError) as error:
            raise _friendly(error) from None
        self._log_cost(CHAT_MODEL, response.usage, "prompt_tokens", "completion_tokens")
        try:
            return json.loads(response.choices[0].message.content or "")
        except ValueError:
            raise SarvamError(
                "Sarvam sent an answer we could not read. Please try again."
            ) from None

    async def decide(self, state: dict, questions: dict) -> dict[str, Any]:
        """Ask Sarvam Prism typed questions about one input."""
        self._need_key()
        try:
            response = await self._client.decisions.create(
                model=DECISION_MODEL,
                state=state,
                questions=questions,
                request_options=REQUEST_OPTIONS,
            )
        except (ApiError, httpx.HTTPError) as error:
            raise _friendly(error) from None
        self._log_cost(DECISION_MODEL, response.usage, "input_tokens", "output_tokens")
        return response.answers


def _friendly(error: Exception) -> SarvamError:
    status = getattr(error, "status_code", None)
    log.warning("Sarvam request failed: %s status=%s", type(error).__name__, status)
    messages = {
        402: "The Sarvam credits have run out.",
        403: "Sarvam did not accept the API key.",
        429: "Too many requests right now. Please wait a moment.",
    }
    return SarvamError(messages.get(status, "Sarvam is not answering right now. Please try again."))


@lru_cache
def get_sarvam() -> Sarvam:
    key = get_settings().sarvam_api_key.get_secret_value()
    return Sarvam(AsyncSarvamAI(api_subscription_key=key) if key else None)
