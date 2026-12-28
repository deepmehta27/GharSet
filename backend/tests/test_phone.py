"""Real calls, with a made-up phone line. Nothing here can ring a phone."""

import asyncio
import json
from datetime import datetime, timedelta

import httpx
import pytest
from fastapi.testclient import TestClient

from app import main, tasks_api
from app.config import Settings, get_settings
from app.main import app
from app.phone import Ended, NotPlaced, Phone, Unsure, get_phone, home_of
from app.sarvam import Sarvam, get_sarvam
from app.task import Call, CallResult
from app.when import IST, now_ist

NOW = datetime(2026, 12, 28, 11, 0, tzinfo=IST)
REAL = {
    "demo_mode": False,
    "voice_agents_key": "fake-key",
    "voice_agents_org": "org",
    "voice_agents_workspace": "ws",
    "voice_agents_agent": "agent",
    "voice_agents_version": 3,
    "voice_agents_connection": "line",
    "voice_agents_number": "+910000000001",
    "owner_name": "Dev",
    "helper_name": "Asha",
    "helper_phone": "+910000000002",
    "helper_agreed": True,
}
PLAN = {"helper_id": "real-asha", "day": "2026-12-29", "arrive_at": "18:00"}
YES = {"confirmed": 0.98, "declined": 0.01, "unclear": 0.01}
SIX = json.dumps(
    {"hour": 6, "minute": None, "period": "not_stated", "day": "not_stated"}
    | {"time_words": "6 baje", "day_words": None}
)


def real(**changes) -> Settings:
    return Settings(_env_file=None, **REAL | changes)


def a_call(**changes) -> Call:
    helper = home_of(real()).helpers[0]
    details = {"id": "c1", "helper": helper, "attempt": 1, "simulated": False, "attempt_id": "a1"}
    times = {"planned_for": datetime(2026, 12, 29, 18), "started_at": NOW}
    return Call(**details | times | {"question": "नमस्ते Asha जी।"} | changes)


def phone(answer) -> tuple[Phone, list[httpx.Request]]:
    """`answer` is what the line says to every request, or a function that decides."""
    asked = []

    def line(request: httpx.Request) -> httpx.Response:
        asked.append(request)
        said = answer(request) if callable(answer) else answer
        if isinstance(said, Exception):
            raise said
        return said

    return Phone(real(), httpx.MockTransport(line)), asked


def attempt(**fields) -> dict:
    return {
        "attempt_id": "a1",
        "connectivity_status": "connected",
        "interaction_id": "20261228/x",
    } | fields


def after(attempts: list[dict], messages: list[tuple[str, str]] = ()):
    """The line, once it knows how the call went."""

    def answer(request: httpx.Request) -> httpx.Response:
        if "/transcripts/" in request.url.path:
            said = [{"role": role, "content": text} for role, text in messages]
            return httpx.Response(200, json={"messages": said})
        return httpx.Response(200, json={"items": attempts, "total": len(attempts)})

    return answer


def test_one_call_with_our_own_words_and_the_right_number():
    line, asked = phone(httpx.Response(200, json={"attempt_id": "a1"}))
    assert asyncio.run(line.ring(a_call())) == "a1"
    (request,) = asked
    assert request.headers["X-API-Key"] == "fake-key"
    assert str(request.url).endswith("/api/outbounds/v1/orgs/org/workspaces/ws/outbounds")
    assert json.loads(request.content) == {
        "app_config": {
            "app_id": "agent",
            "app_version": 3,
            "connection_config": {
                "connection_id": "line",
                "agent_phone_number": "+910000000001",
            },
            "app_overrides": {
                "initial_bot_message": "नमस्ते Asha जी।",
                "initial_language_name": "Hindi",
            },
        },
        "user_config": {"user_phone_number": "+910000000002"},
    }


@pytest.mark.parametrize(
    ("answer", "problem"),
    [
        (httpx.ConnectError("down"), NotPlaced),
        (httpx.ConnectTimeout("slow"), NotPlaced),
        (httpx.Response(422, json={"detail": "+910000000002 is wrong"}), NotPlaced),
        (httpx.Response(401), NotPlaced),
        # From here on it may be ringing already.
        (httpx.ReadTimeout("slow"), Unsure),
        (httpx.Response(500), Unsure),
        (httpx.Response(200, json={"hello": 1}), Unsure),
        (httpx.Response(200, text="not json"), Unsure),
    ],
)
def test_a_call_is_never_placed_twice_and_the_log_has_no_phone_number(answer, problem, caplog):
    line, asked = phone(answer)
    with pytest.raises(problem):
        asyncio.run(line.ring(a_call()))
    assert len(asked) == 1
    assert caplog.text
    assert "+91" not in caplog.text and "fake-key" not in caplog.text


@pytest.mark.parametrize(
    ("attempts", "ended"),
    [
        ([], None),
        ([attempt(attempt_id="someone else", connectivity_status="busy")], None),
        ([attempt(connectivity_status=None)], None),
        # They are still talking.
        ([attempt(end_datetime=None)], None),
        ([attempt(connectivity_status="no_answer")], Ended(CallResult.NO_ANSWER)),
        ([attempt(connectivity_status="busy")], Ended(CallResult.BUSY)),
        ([attempt(connectivity_status="failed")], Ended(CallResult.FAILED)),
        ([attempt(end_datetime="x", ended_by="VOICEMAIL")], Ended(CallResult.NO_ANSWER)),
        (
            [attempt(end_datetime="x", ended_by="USER_ENDS")],
            Ended(CallResult.CONNECTED, "Hello? Haan ji. 6 baje aa jaungi."),
        ),
    ],
)
def test_how_a_call_went(attempts, ended):
    said = [
        ("assistant", "नमस्ते"),
        ("user", "Hello?"),
        ("user", " Haan ji "),
        ("user", ""),
        ("assistant", "धन्यवाद"),
        ("user", "6 baje aa jaungi"),
    ]
    line, asked = phone(after(attempts, said))
    assert asyncio.run(line.ended(a_call(), NOW)) == ended
    question = asked[0].url
    assert question.path == "/api/analytics/v1/org/ws/agent/attempts"
    only = [{"field": "attempt_id", "operator": "equals", "value": "a1"}]
    assert json.loads(question.params["filter_conditions"]) == only
    assert question.params["end_datetime"] == NOW.isoformat()


def test_we_wait_a_little_for_the_words():
    line, _ = phone(after([attempt(end_datetime="x", duration_in_seconds=30)]))
    call = a_call()
    assert asyncio.run(line.ended(call, NOW + timedelta(seconds=119))) is None
    silent = Ended(CallResult.CONNECTED, "")
    assert asyncio.run(line.ended(call, NOW + timedelta(seconds=120))) == silent


@pytest.mark.parametrize(
    "answer",
    [httpx.ReadTimeout("slow"), httpx.Response(429), httpx.Response(200, json={"items": None})],
)
def test_if_we_cant_ask_we_ask_again_later(answer):
    line, _ = phone(answer)
    assert asyncio.run(line.ended(a_call(), NOW)) is None


class FakeLine:
    """A phone that does what the test says."""

    def __init__(self):
        self.rang: list[Call] = []
        self.fails: Exception | None = None
        self.result: Ended | None = None

    async def ring(self, call: Call) -> str:
        self.rang.append(call)
        if self.fails:
            raise self.fails
        return "a1"

    async def ended(self, call: Call, now: datetime) -> Ended | None:
        assert call.attempt_id == "a1"
        return self.result


@pytest.fixture
def line():
    return FakeLine()


@pytest.fixture
def clock():
    return {"now": NOW}


@pytest.fixture
def client(settings, line, clock, fake_sarvam, monkeypatch):
    for name, value in real().model_dump(include=REAL.keys()).items():
        setattr(settings, name, value)
    monkeypatch.setattr(main, "get_settings", lambda: settings)
    sarvam, _ = fake_sarvam(chat=SIX, answer=YES)
    app.dependency_overrides = {
        now_ist: lambda: clock["now"],
        get_settings: lambda: settings,
        get_sarvam: lambda: sarvam,
        get_phone: lambda: line,
    }
    with TestClient(app) as client:
        yield client
    app.dependency_overrides = {}


def press(client, task, action="call"):
    body = {"action": action, "version": task["version"]}
    return client.post(f"/api/tasks/{task['id']}/actions", json=body)


def ask(client, task):
    return client.post(f"/api/tasks/{task['id']}/calls/{task['calls'][-1]['id']}/result", json={})


def called(client) -> dict:
    return press(client, client.post("/api/tasks", json=PLAN).json()).json()


def test_a_real_call_from_the_tap_to_a_checked_yes(client, line):
    (helper,) = client.get("/api/helpers").json()
    assert (helper["name"], helper["real"], "phone" in str(helper)) == ("Asha", True, False)
    task = client.post("/api/tasks", json=PLAN).json()
    assert (task["simulated"], line.rang) == (False, [])

    task = press(client, task).json()
    (call,) = line.rang
    assert call.question.startswith("नमस्ते Asha जी। मैं Dev जी की AI असिस्टेंट हूं।")
    assert (task["status"], task["calls"][0]["simulated"]) == ("calling", False)
    assert ask(client, task).json()["status"] == "calling"

    line.result = Ended(CallResult.CONNECTED, "Haan ji. 6 baje aa jaungi.")
    # First the words, so nobody stares at an old screen while the models think.
    task = ask(client, task).json()
    assert (task["status"], task["calls"][0]["reply"]) == ("calling", "Haan ji. 6 baje aa jaungi.")
    assert client.get(f"/api/tasks/{task['id']}").json()["calls"][0]["reply"]
    task = ask(client, task).json()
    assert (task["status"], task["headline"]) == (
        "confirmed",
        "Sorted. Asha, 6 PM, confirmed.",
    )
    assert task["calls"][0]["reply"] == "Haan ji. 6 baje aa jaungi."
    # Asking again changes nothing.
    assert ask(client, task).json()["version"] == task["version"]
    assert len(line.rang) == 1


def test_a_double_tap_rings_once(client, line):
    task = client.post("/api/tasks", json=PLAN).json()
    assert [press(client, task).status_code for _ in range(2)] == [200, 409]
    assert len(line.rang) == 1


@pytest.mark.parametrize(
    ("fails", "result", "headline"),
    [
        (NotPlaced(), "failed", "The call to Asha didn't go through."),
        (Unsure(), "unknown", "I don't know how the call to Asha went. Please ask them."),
    ],
)
def test_a_call_that_we_could_not_place(client, line, fails, result, headline):
    line.fails = fails
    task = called(client)
    assert (task["calls"][0]["result"], task["headline"]) == (result, headline)
    # We never try again by ourselves.
    assert [option["action"] for option in task["options"]] == ["call_again", "stop"]
    assert len(line.rang) == 1


def test_no_words_is_not_a_yes(client, line):
    # And no model has to look at it.
    app.dependency_overrides[get_sarvam] = lambda: Sarvam(None)
    task = called(client)
    line.result = Ended(CallResult.CONNECTED, "")
    task = ask(client, task).json()
    assert task["headline"] == "No clear answer from Asha."
    assert task["calls"][0]["verdict"]["outcome"] == "unclear"
    assert task["can_say_yes"] is False


def test_nobody_picked_up(client, line):
    task = called(client)
    line.result = Ended(CallResult.NO_ANSWER)
    task = ask(client, task).json()
    assert task["headline"] == "Asha didn't pick up."
    # In a simulation "haan" may call again. A phone that really rings needs a tap.
    assert (task["options"][0]["action"], task["can_say_yes"]) == ("call_again", False)


def test_after_a_while_we_say_that_we_dont_know(client, clock):
    task = called(client)
    clock["now"] = NOW + timedelta(minutes=5, seconds=59)
    assert ask(client, task).json()["status"] == "calling"
    clock["now"] = NOW + timedelta(minutes=6)
    task = ask(client, task).json()
    assert (task["calls"][0]["result"], task["says"]) == ("unknown", {})


def test_stopping_does_not_pretend_to_hang_up(client):
    task = press(client, called(client), "stop").json()
    wanted = "Stopped, but I can't hang up a real call. Please tell Asha yourself."
    assert (task["status"], task["headline"]) == ("cancelled", wanted)


def test_if_the_models_are_down_the_words_are_judged_later(client, line, fake_sarvam):
    task = called(client)
    line.result = Ended(CallResult.CONNECTED, "Haan, 6 baje aa jaungi.")
    working = app.dependency_overrides[get_sarvam]
    app.dependency_overrides[get_sarvam] = lambda: Sarvam(None)
    # Never one of our saved answers, because a real person said something else.
    assert [ask(client, task).status_code for _ in range(2)] == [200, 503]
    app.dependency_overrides[get_sarvam] = working
    assert [ask(client, task).json()["status"] for _ in range(2)] == ["calling", "confirmed"]


def test_their_words_are_judged_only_once(client, line, monkeypatch):
    task = called(client)
    line.result = Ended(CallResult.CONNECTED, "Haan, 6 baje aa jaungi.")
    ask(client, task)
    judged = []

    async def still_thinking(store, sarvam, limits, home, task_id, *_):
        judged.append(task_id)
        return await store.get(task_id)

    monkeypatch.setattr(tasks_api, "judge_call", still_thinking)
    # Another tab asks while the models think. That must not cost money twice.
    assert [ask(client, task).json()["status"] for _ in range(3)] == ["calling"] * 3
    assert judged == [task["id"]]


def test_someone_who_wants_no_calls_is_never_called_again(client, line, fake_sarvam):
    no = {"confirmed": 0.01, "declined": 0.98, "unclear": 0.01}
    sarvam, _ = fake_sarvam(chat=SIX, answer=no, no_more_calls=0.99)
    app.dependency_overrides[get_sarvam] = lambda: sarvam
    task = called(client)
    line.result = Ended(CallResult.CONNECTED, "Nahi aaungi. Dobara phone mat karna.")
    ask(client, task)
    assert "asked me not to call again" in ask(client, task).json()["headline"]

    again = press(client, client.post("/api/tasks", json=PLAN).json())
    assert (again.status_code, len(line.rang)) == (409, 1)


def test_without_their_ok_nobody_is_called(client, settings, line):
    settings.helper_agreed = False
    refused = client.post("/api/tasks", json=PLAN)
    assert refused.json()["error"] == "Asha has not agreed to these calls."
    assert line.rang == []


def test_a_real_task_can_only_ring_from_the_owners_computer(client, line):
    task = client.post("/api/tasks", json=PLAN).json()
    app.dependency_overrides[get_phone] = lambda: None
    refused = press(client, task)
    assert refused.json()["error"] == "Real calls only work on the owner's computer."
    # Nothing was saved, so nobody waits for a call that never started.
    assert client.get(f"/api/tasks/{task['id']}").json()["calls"] == []


def test_nobody_can_play_a_real_helper(client):
    task = called(client)
    path = f"/api/tasks/{task['id']}/calls/{task['calls'][0]['id']}"
    assert client.post(f"{path}/simulate", json={"reply": "Haan, 6 baje"}).status_code == 409


def test_demo_mode_has_no_phone():
    get_phone.cache_clear()
    assert get_phone() is None


def test_the_check_before_the_first_call_only_asks():
    line, asked = phone(after([]))
    assert asyncio.run(line.check(NOW)) == 0
    assert [request.method for request in asked] == ["GET"]
