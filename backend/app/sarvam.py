"""The only place that talks to Sarvam's model APIs."""

import asyncio
import base64
import json
import logging
from functools import lru_cache
from typing import Any
from uuid import uuid4

import httpx
from sarvamai import AsyncSarvamAI
from sarvamai.core.api_error import ApiError

from app.config import get_settings

log = logging.getLogger("gharset.sarvam")

CHAT_MODEL = "sarvam-105b"
DECISION_MODEL = "sarvam-prism"
SPEAKING_MODEL = "bulbul:v4-flash"
LISTENING_MODEL = "saaras:v4"
# A bit faster than normal, so nobody waits long for their turn. `clips` has the same speed.
PACE = 1.1
TRANSLATION_MODEL = "mayura:v1"
PHOTO_MODEL = "gemma4"  # An open model on Sarvam's Token Factory

# Rupees per 1 million tokens, from docs.sarvam.ai pricing on 25 Dec 2026.
RATES = {CHAT_MODEL: (10.0, 25.0), DECISION_MODEL: (4.0, 0.0), PHOTO_MODEL: (35.0, 90.0)}

RUPEES_PER_CHARACTER = 0.002  # Speaking and translating
RUPEES_PER_MINUTE = 0.5  # Listening, with Saaras or Dictate
RUPEES_PER_PAGE = 0.5  # Reading a page, with Document AI

# One retry at most, so a bad moment never turns into a loop of paid calls.
REQUEST_OPTIONS = {"max_retries": 1, "timeout_in_seconds": 30}

# Document AI reads in the background. It needs about 2 seconds for one page.
ASK_AGAIN_SECONDS = 0.7
READ = {"completed", "partially_completed"}
NOT_READ = {"failed", "rejected"}
# For these it writes a description of its own, and we only want what is on the paper.
PICTURES = {"image", "photograph", "chart", "diagram", "advertisement", "signature"}

COPY_THE_PAGE = """Copy the writing in this photo exactly as it is, line by line, in the same script.
Don't translate, correct or add anything. If there is no writing in it, answer only with -"""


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
        for _ in range(2):  # About 1 in 50 answers can't be read, so we ask once more.
            answer = await self._ask_for_json(name, system, user, schema)
            if answer is not None:
                return answer
        raise SarvamError("Sarvam sent an answer we could not read. Please try again.")

    async def _ask_for_json(self, name: str, system: str, user: str, schema: dict) -> dict | None:
        try:
            response = await self._client.chat.completions_v2(
                model=CHAT_MODEL,
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
                temperature=0,
                max_tokens=1200,
                response_format={
                    "type": "json_schema",
                    "json_schema": {"name": name, "strict": True, "schema": schema},
                },
                request_options=REQUEST_OPTIONS,
            )
        except (ApiError, httpx.HTTPError) as error:
            raise _friendly(error) from None
        self._log_cost(CHAT_MODEL, response.usage, "prompt_tokens", "completion_tokens")
        choice = response.choices[0]
        try:
            return json.loads(choice.message.content or "")
        except ValueError:
            length = len(choice.message.content or "")
            reason = getattr(choice, "finish_reason", None)
            log.warning("Unreadable answer: finish=%s length=%s", reason, length)
            return None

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

    async def speak(self, text: str, language: str, voice: str) -> bytes:
        """Bulbul reads the text aloud. Returns an MP3."""
        self._need_key()
        try:
            response = await self._client.text_to_speech.convert(
                model=SPEAKING_MODEL,
                text=text,
                language_code=language,
                speaker=voice,
                output_audio_codec="mp3",
                pace=PACE,
                request_options=REQUEST_OPTIONS,
            )
        except (ApiError, httpx.HTTPError) as error:
            raise _friendly(error) from None
        self._log_rupees(SPEAKING_MODEL, len(text) * RUPEES_PER_CHARACTER)
        return base64.b64decode(response.audios[0])

    async def hear(self, audio: bytes, kind: str) -> str:
        """Saaras writes down what was said, word for word, in any of its languages."""
        self._need_key()
        try:
            response = await self._client.speech_to_text.transcribe(
                model=LISTENING_MODEL,
                file=("reply", audio, kind),
                mode="transcribe",
                language_code="unknown",
                request_options=REQUEST_OPTIONS,
            )
        except (ApiError, httpx.HTTPError) as error:
            raise _friendly(error) from None
        self._log_rupees(LISTENING_MODEL, None)
        return response.transcript.strip()

    async def take_dictation(
        self, audio: bytes, kind: str, names: list[str]
    ) -> tuple[str, str | None]:
        """Dictate writes what the user meant: no "um", times in digits, our helpers' names. It also
        tells us which language it heard, as a code like "hi-IN"."""
        self._need_key()
        try:
            response = await self._client.dictate.transcribe(
                file=("request", audio, kind),
                mode="codemix",
                language_code="auto",
                vocabulary=[{"word": name} for name in names],
                request_options=REQUEST_OPTIONS,
            )
        except (ApiError, httpx.HTTPError) as error:
            raise _friendly(error) from None
        self._log_rupees("dictate", response.usage.audio_duration_s / 60 * RUPEES_PER_MINUTE)
        return response.text.strip(), response.language_code

    async def read_page(self, photo: bytes) -> str:
        """Document AI reads what is on a photo, also handwriting, in any Indian language."""
        self._need_key()
        docs = self._client.doc_ai
        try:
            job = await docs.parse(
                file=[("list.jpg", photo, "image/jpeg")],
                content_type="handwritten",
                output_format="json",
                auto_orient=True,
                # So a second try can never become a second page to pay for.
                idempotency_key=uuid4().hex,
                request_options=REQUEST_OPTIONS,
            )
            self._log_rupees("document-ai", RUPEES_PER_PAGE)
            while (status := await self._status_of(job.job_id)) not in READ | NOT_READ:
                await asyncio.sleep(ASK_AGAIN_SECONDS)
            if status in NOT_READ:
                raise SarvamError("Sarvam could not read that photo.")
            results = await docs.get_results(job_id=job.job_id, request_options=REQUEST_OPTIONS)
        except (ApiError, httpx.HTTPError) as error:
            raise _friendly(error) from None
        pages = [page for document in results.documents for page in document.pages or []]
        blocks = [block for page in pages for block in page.blocks or []]
        return "\n".join(b.text for b in blocks if b.text and b.layout_tag not in PICTURES)

    async def _status_of(self, job_id: str) -> str:
        docs = self._client.doc_ai
        return (await docs.get_status(job_id=job_id, request_options=REQUEST_OPTIONS)).status

    async def copy_photo(self, photo: bytes) -> str:
        """Gemma 4 reads the same photo. It works in another way, so it makes other mistakes."""
        self._need_key()
        picture = f"data:image/jpeg;base64,{base64.b64encode(photo).decode()}"
        try:
            response = await self._client.chat.completions_v2(
                model=PHOTO_MODEL,
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": COPY_THE_PAGE},
                            {"type": "image_url", "image_url": {"url": picture}},
                        ],
                    }
                ],
                temperature=0,
                max_tokens=500,
                request_options=REQUEST_OPTIONS,
            )
        except (ApiError, httpx.HTTPError) as error:
            raise _friendly(error) from None
        self._log_cost(PHOTO_MODEL, response.usage, "prompt_tokens", "completion_tokens")
        return response.choices[0].message.content or ""

    async def in_english(self, text: str) -> str:
        return (await self._translate(text, "en-IN", "modern-colloquial")).translated_text.strip()

    async def in_hindi(self, text: str) -> str:
        # The modern style keeps English words, like "village" for "गाँव".
        response = await self._translate(text, "hi-IN", "classic-colloquial")
        # Hindi in Hindi letters can be read as it is. Translating it would only reword it.
        hindi = getattr(response, "source_language_code", None) == "hi-IN"
        if hindi and any("\u0900" <= letter <= "\u097f" for letter in text):
            return text
        return response.translated_text.strip()

    async def _translate(self, text: str, target: str, mode: str):
        self._need_key()
        try:
            response = await self._client.text.translate(
                model=TRANSLATION_MODEL,
                input=text,
                source_language_code="auto",
                target_language_code=target,
                mode=mode,
                request_options=REQUEST_OPTIONS,
            )
        except (ApiError, httpx.HTTPError) as error:
            raise _friendly(error) from None
        self._log_rupees(TRANSLATION_MODEL, len(text) * RUPEES_PER_CHARACTER)
        return response

    def _log_rupees(self, model: str, rupees: float | None) -> None:
        """Saaras doesn't say how long the recording was, so there the cost is unknown."""
        self.requests += 1
        self.rupees += rupees or 0
        log.info("%s cost=%s", model, "unknown" if rupees is None else f"Rs {rupees:.5f}")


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
