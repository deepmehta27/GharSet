import base64
import os

# These win over backend/.env, so a test can never use your real key or your real database.
os.environ.update(SARVAM_API_KEY="", DATABASE_URL="", DATABASE_OWNER_URL="", DEMO_MODE="true")
os.environ.update(VOICE_AGENTS_KEY="", HELPER_PHONE="")

import socket
from types import SimpleNamespace

import psycopg
import pytest
from psycopg.conninfo import conninfo_to_dict, make_conninfo

from app.config import Settings
from app.sarvam import Sarvam
from app.setup_database import set_up

# The owner's address of an empty local database. Tests delete everything in it.
OWNER_URL = os.environ.get("TEST_DATABASE_URL", "")


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    """Tests must never spend credits or place a call."""

    def blocked(*args, **kwargs):
        raise AssertionError("A test tried to use the network")

    monkeypatch.setattr(socket.socket, "connect", blocked)
    monkeypatch.setattr(socket, "getaddrinfo", blocked)


def pytest_configure():
    host = conninfo_to_dict(OWNER_URL).get("host", "")
    if OWNER_URL and host not in ("localhost", "127.0.0.1"):
        pytest.exit("Tests erase their database, so TEST_DATABASE_URL must be on this computer.", 2)


@pytest.fixture(scope="session")
def app_url():
    """The app's own login on the test database, made by the real setup."""
    if not OWNER_URL:
        pytest.skip("Set TEST_DATABASE_URL to also test with Postgres")
    url = make_conninfo(OWNER_URL, user="gharset_app", password="only-for-tests")
    set_up(OWNER_URL, url)
    return url


@pytest.fixture
def owner_db(app_url):
    with psycopg.connect(OWNER_URL, autocommit=True) as db:
        db.execute("TRUNCATE tasks, do_not_call, uses")
        yield db


@pytest.fixture(params=["memory", "postgres"])
def settings(request):
    """Everything that uses this runs twice: in memory and with a real Postgres."""
    url = ""
    if request.param == "postgres":
        request.getfixturevalue("owner_db")
        url = request.getfixturevalue("app_url")
    return Settings(_env_file=None, demo_mode=True, database_url=url)


class FakeClient:
    """Stands in for the Sarvam SDK and replays saved answers."""

    def __init__(
        self,
        chat: str = "{}",
        answer: dict | None = None,
        contradiction: float = 0.0,
        other_time: float = 0.0,
        no_more_calls: float = 0.0,
        holds_back: float = 0.0,
        maybe: float = 0.0,
        heard: str = "",
        spoken_in: str | None = "hi-IN",
        english: str = "",
        written_in: str | None = None,
        page: list[tuple[str, str]] | None = None,
        page_steps: tuple[str, ...] = ("completed",),
        copy: str = "",
    ):
        self.chat_requests: list[dict] = []
        self.decision_requests: list[dict] = []
        # Speaking, listening and translating.
        self.voice_requests: list[dict] = []

        def voice(**answer):
            async def respond(**kwargs):
                self.voice_requests.append(kwargs)
                return SimpleNamespace(**answer)

            return respond

        async def completions_v2(**kwargs):
            self.chat_requests.append(kwargs)
            content = copy if kwargs["model"] == "gemma4" else chat
            message = SimpleNamespace(message=SimpleNamespace(content=content))
            usage = SimpleNamespace(prompt_tokens=1000, completion_tokens=100)
            return SimpleNamespace(choices=[message], usage=usage)

        async def create(**kwargs):
            self.decision_requests.append(kwargs)
            return SimpleNamespace(
                answers={
                    "answer": SimpleNamespace(probabilities=answer),
                    "contradiction": SimpleNamespace(noul=contradiction),
                    "other_time": SimpleNamespace(noul=other_time),
                    "no_more_calls": SimpleNamespace(noul=no_more_calls),
                    "holds_back": SimpleNamespace(noul=holds_back),
                    "maybe": SimpleNamespace(noul=maybe),
                },
                usage=SimpleNamespace(input_tokens=500, output_tokens=0),
            )

        # Document AI: hand in a page, ask until it is done, and get its blocks.
        self.page_requests: list[dict] = []
        steps = iter(page_steps)

        async def parse(**kwargs):
            self.page_requests.append(kwargs)
            return SimpleNamespace(job_id="j1")

        async def get_status(**kwargs):
            return SimpleNamespace(status=next(steps))

        async def get_results(**kwargs):
            blocks = [SimpleNamespace(layout_tag=tag, text=text) for tag, text in page or []]
            pages = [SimpleNamespace(blocks=blocks)]
            return SimpleNamespace(documents=[SimpleNamespace(pages=pages)])

        self.doc_ai = SimpleNamespace(parse=parse, get_status=get_status, get_results=get_results)
        self.chat = SimpleNamespace(completions_v2=completions_v2)
        self.decisions = SimpleNamespace(create=create)
        spoken = base64.b64encode(b"new mp3").decode()
        self.text_to_speech = SimpleNamespace(convert=voice(audios=[spoken]))
        self.speech_to_text = SimpleNamespace(transcribe=voice(transcript=heard))
        self.text = SimpleNamespace(
            translate=voice(translated_text=english, source_language_code=written_in)
        )
        usage = SimpleNamespace(audio_duration_s=4.0)
        self.dictate = SimpleNamespace(
            transcribe=voice(text=heard, language_code=spoken_in, usage=usage)
        )


@pytest.fixture
def fake_sarvam():
    def make(**kwargs):
        client = FakeClient(**kwargs)
        return Sarvam(client), client

    return make
