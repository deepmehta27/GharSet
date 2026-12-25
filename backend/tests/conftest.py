import socket
from types import SimpleNamespace

import pytest

from app.sarvam import Sarvam


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    """Tests must never spend credits or place a call."""

    def blocked(*args, **kwargs):
        raise AssertionError("A test tried to use the network")

    monkeypatch.setattr(socket.socket, "connect", blocked)
    monkeypatch.setattr(socket, "getaddrinfo", blocked)


class FakeClient:
    """Stands in for the Sarvam SDK and replays saved answers."""

    def __init__(
        self,
        chat: str = "{}",
        answer: dict | None = None,
        contradiction: float = 0.0,
        other_time: float = 0.0,
        no_more_calls: float = 0.0,
    ):
        self.chat_requests: list[dict] = []
        self.decision_requests: list[dict] = []

        async def completions_v2(**kwargs):
            self.chat_requests.append(kwargs)
            message = SimpleNamespace(message=SimpleNamespace(content=chat))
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
                },
                usage=SimpleNamespace(input_tokens=500, output_tokens=0),
            )

        self.chat = SimpleNamespace(completions_v2=completions_v2)
        self.decisions = SimpleNamespace(create=create)


@pytest.fixture
def fake_sarvam():
    def make(**kwargs):
        client = FakeClient(**kwargs)
        return Sarvam(client), client

    return make
