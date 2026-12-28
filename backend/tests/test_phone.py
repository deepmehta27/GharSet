"""Real calls, with a made-up phone line. Nothing here can ring a phone."""

import asyncio
import json
import time
from datetime import datetime, timedelta

import httpx
import pytest
from fastapi.testclient import TestClient

from app import tasks_api
from app.config import Settings, get_settings
from app.main import app
from app.phone import Ended, NotPlaced, Phone, Unsure, get_phone, home_of
from app.sarvam import Sarvam, SarvamError, get_sarvam
from app.task import Call, CallResult
from app.tasks_api import Following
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


def test_no_answer_is_not_the_same_as_no_words_yet():
    over = attempt(end_datetime="x")

    def words(answer) -> str | None:
        line, _ = phone(answer)
        ended = asyncio.run(line.ended(a_call(), NOW))
        assert ended.result == CallResult.CONNECTED
        return ended.reply

    assert words(after([over], [("assistant", "नमस्ते")])) == ""
    # Sarvam hasn't written it down yet.
    assert words(after([over])) is None
    assert words(after([over | {"interaction_id": None}])) is None

    def not_there(request: httpx.Request) -> httpx.Response:
        missing = "/transcripts/" in request.url.path
        return httpx.Response(404) if missing else after([over])(request)

    assert words(not_there) is None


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
        self.asked = 0
        self.breaks: list[Exception] = []

    async def ring(self, call: Call) -> str:
        self.rang.append(call)
        if self.fails:
            raise self.fails
        return "a1"

    async def ended(self, call: Call, now: datetime) -> Ended | None:
        assert call.attempt_id == "a1"
        self.asked += 1
        if self.breaks:
            raise self.breaks.pop()
        return self.result


@pytest.fixture
def line():
    return FakeLine()


@pytest.fixture
def clock():
    return {"now": NOW}


@pytest.fixture
def client(settings, line, clock, fake_sarvam, monkeypatch):
    monkeypatch.setattr("app.main.get_settings", lambda: settings)
    monkeypatch.setattr(tasks_api, "now_ist", lambda: clock["now"])
    monkeypatch.setattr(tasks_api, "ASK_SECONDS", 0.01)
    monkeypatch.setattr(tasks_api, "JUDGE_AGAIN_SECONDS", (0.01, 0.01))
    sarvam, _ = fake_sarvam(chat=SIX, answer=YES)
    app.dependency_overrides = {
        now_ist: lambda: clock["now"],
        get_settings: lambda: settings,
        get_sarvam: lambda: sarvam,
        get_phone: lambda: line,
    }
    with TestClient(app) as client:
        # Only now, because real calls need a database and this also runs in memory.
        for name, value in real().model_dump(include=REAL.keys()).items():
            setattr(settings, name, value)
        yield client
    app.dependency_overrides = {}


def press(client, task, action="call"):
    body = {"action": action, "version": task["version"]}
    return client.post(f"/api/tasks/{task['id']}/actions", json=body)


def ask(client, task):
    return client.post(f"/api/tasks/{task['id']}/calls/{task['calls'][-1]['id']}/result", json={})


def new_call(client):
    return press(client, client.post("/api/tasks", json=PLAN).json())


def called(client) -> dict:
    return new_call(client).json()


def look(client, task) -> dict:
    """Only looks, like somebody who opens the page again. It never helps the call along."""
    return client.get(f"/api/tasks/{task['id']}").json()


def until(true) -> None:
    for _ in range(500):
        if true():
            return
        time.sleep(0.01)
    raise AssertionError("That never happened")


def over(client, task) -> dict:
    until(lambda: look(client, task)["calls"][-1]["ended_at"])
    return look(client, task)


def still_calling(client, line, task) -> bool:
    """Also after we asked the line two more times."""
    before = line.asked
    until(lambda: line.asked >= before + 2)
    return look(client, task)["status"] == "calling"


def test_a_real_call_from_the_tap_to_a_checked_yes(client, line):
    (helper,) = client.get("/api/helpers").json()
    assert (helper["name"], helper["real"], "phone" in str(helper)) == ("Asha", True, False)
    task = client.post("/api/tasks", json=PLAN).json()
    assert (task["simulated"], line.rang) == (False, [])

    task = press(client, task).json()
    (call,) = line.rang
    assert call.question.startswith("नमस्ते Asha जी। मैं Dev जी की AI असिस्टेंट हूं।")
    assert (task["status"], task["calls"][0]["simulated"]) == ("calling", False)
    assert still_calling(client, line, task)
    assert ask(client, task).json()["status"] == "calling"

    # Nobody has to ask for it, so a closed page loses nothing.
    line.result = Ended(CallResult.CONNECTED, "Haan ji. 6 baje aa jaungi.")
    task = over(client, task)
    assert (task["status"], task["headline"]) == ("confirmed", "Sorted. Asha, 6 PM, confirmed.")
    assert task["calls"][0]["reply"] == "Haan ji. 6 baje aa jaungi."
    # Asking again changes nothing.
    assert ask(client, task).json() == task
    assert len(line.rang) == 1


def test_after_a_real_call_we_already_know_what_it_means(client, line, fake_sarvam):
    """Nobody waits at the screen for it, and the page may be closed."""
    sarvam, _ = fake_sarvam(chat=SIX, answer=YES, english="Yes. I'll come at 6.")
    app.dependency_overrides[get_sarvam] = lambda: sarvam
    task = called(client)
    line.result = Ended(CallResult.CONNECTED, "Haan ji. 6 baje aa jaungi.")
    (call,) = over(client, task)["calls"]
    assert (call["reply_en"], call["meaning_due"]) == ("Yes. I'll come at 6.", False)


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
    assert (len(line.rang), line.asked) == (1, 0)


@pytest.mark.parametrize(
    ("words", "result", "headline"),
    [
        ("", "connected", "No clear answer from Asha."),
        # There is no transcript, so we can't say that they were silent.
        (None, "unknown", "I don't know how the call to Asha went. Please ask them."),
    ],
)
def test_no_words_is_not_a_yes(client, line, clock, words, result, headline):
    # And no model has to look at it.
    app.dependency_overrides[get_sarvam] = lambda: Sarvam(None)
    task = called(client)
    line.result = Ended(CallResult.CONNECTED, words)
    assert still_calling(client, line, task)
    clock["now"] = NOW + timedelta(seconds=90)
    task = over(client, task)
    assert (task["calls"][0]["result"], task["headline"]) == (result, headline)
    assert task["can_say_yes"] is False


def test_ringing_and_talking_dont_eat_into_the_wait_for_their_words(client, line, clock):
    task = called(client)
    clock["now"] = NOW + timedelta(minutes=5, seconds=50)
    line.result = Ended(CallResult.CONNECTED)
    assert still_calling(client, line, task)
    clock["now"] += timedelta(seconds=89)
    assert still_calling(client, line, task)
    # Even if we can't ask for a moment.
    line.result = None
    assert still_calling(client, line, task)
    line.result = Ended(CallResult.CONNECTED, "Haan, 6 baje aa jaungi.")
    assert over(client, task)["status"] == "confirmed"


def test_nobody_picked_up(client, line):
    task = called(client)
    line.result = Ended(CallResult.NO_ANSWER)
    task = over(client, task)
    assert task["headline"] == "Asha didn't pick up."
    # In a simulation "haan" may call again. A phone that really rings needs a tap.
    assert (task["options"][0]["action"], task["can_say_yes"]) == ("call_again", False)


def test_after_a_while_we_say_that_we_dont_know(client, line, clock):
    task = called(client)
    clock["now"] = NOW + timedelta(minutes=5, seconds=59)
    assert still_calling(client, line, task)
    clock["now"] = NOW + timedelta(minutes=6)
    task = over(client, task)
    assert (task["calls"][0]["result"], task["says"]) == ("unknown", {})


def test_stopping_does_not_pretend_to_hang_up_and_still_hears_a_yes(client, line):
    task = press(client, called(client), "stop").json()
    wanted = "Stopped, but I can't hang up a real call. Please tell Asha yourself."
    assert (task["status"], task["headline"]) == ("cancelled", wanted)
    line.result = Ended(CallResult.CONNECTED, "Haan, 6 baje aa jaungi.")
    task = over(client, task)
    said = "Stopped, but Asha said yes. Please tell them."
    assert (task["status"], task["headline"]) == ("cancelled", said)


NO = {"confirmed": 0.01, "declined": 0.98, "unclear": 0.01}


@pytest.mark.parametrize("stopped", [False, True])
def test_someone_who_wants_no_calls_is_never_called_again(client, line, fake_sarvam, stopped):
    sarvam, _ = fake_sarvam(chat=SIX, answer=NO, no_more_calls=0.99)
    app.dependency_overrides[get_sarvam] = lambda: sarvam
    task = called(client)
    if stopped:
        press(client, task, "stop")
    line.result = Ended(CallResult.CONNECTED, "Nahi aaungi. Dobara phone mat karna.")
    task = over(client, task)
    assert ("asked me not to call again" in task["headline"]) != stopped

    assert (new_call(client).status_code, len(line.rang)) == (409, 1)


def judge(monkeypatch, broken: int) -> list[str]:
    """The models are down for the first `broken` answers. Returns every answer they got."""
    really, asked = tasks_api.judge_reply, []

    async def judge_reply(sarvam, question, reply, *rest):
        asked.append(reply)
        if len(asked) <= broken:
            raise SarvamError("Sarvam is not answering right now. Please try again.")
        return await really(sarvam, question, reply, *rest)

    monkeypatch.setattr(tasks_api, "judge_reply", judge_reply)
    return asked


HERS = "Haan, 6 baje aa jaungi."


def test_if_the_models_are_down_for_a_moment_we_try_again(client, line, monkeypatch):
    asked = judge(monkeypatch, broken=2)
    line.result = Ended(CallResult.CONNECTED, HERS)
    assert over(client, called(client))["status"] == "confirmed"
    assert asked == [HERS] * 3


def test_if_the_models_stay_down_the_user_reads_it(client, line, monkeypatch):
    asked = judge(monkeypatch, broken=99)
    line.result = Ended(CallResult.CONNECTED, HERS)
    task = over(client, called(client))
    # Never one of our saved answers, because a real person said something else.
    assert task["headline"] == "I couldn't check what Asha said. Please read it yourself."
    assert (task["status"], task["calls"][0]["reply"]) == ("needs_decision", HERS)
    # Not a yes, and we don't tell them out loud that it wasn't one.
    assert (task["can_say_yes"], task["says"]) == (False, {})
    assert "accept_yes" not in [option["action"] for option in task["options"]]
    # However often the app asks.
    assert [ask(client, task).json()["status"] for _ in range(20)] == ["needs_decision"] * 20
    assert asked == [HERS] * 3


def test_the_words_are_there_while_we_judge_them_and_stop_works(client, line, monkeypatch):
    monkeypatch.setattr(tasks_api, "JUDGE_AGAIN_SECONDS", (60, 60))
    judge(monkeypatch, broken=1)
    task = called(client)
    line.result = Ended(CallResult.CONNECTED, HERS)
    until(lambda: ask(client, task).json()["calls"][0]["reply"] == HERS)
    until(lambda: look(client, task)["calls"][0]["replied_at"] is None)
    task = look(client, task)
    assert (task["status"], task["calls"][0]["reply"]) == ("calling", HERS)
    # They have hung up already, so there is nothing to tell them.
    assert press(client, task, "stop").json()["headline"] == "Stopped. No one is booked."


def test_their_words_are_judged_only_once(client, line, monkeypatch):
    judged = []

    async def thinking(*_):
        judged.append(1)
        await asyncio.sleep(60)

    monkeypatch.setattr(tasks_api, "judge_reply", thinking)
    line.result = Ended(CallResult.CONNECTED, HERS)
    task = called(client)
    until(lambda: judged)
    first = app.state.following
    # A second server gets the question, while the first one still waits for the models.
    app.state.following = Following()
    try:
        for _ in range(20):
            assert ask(client, task).json()["status"] == "calling"
            time.sleep(0.01)
        assert judged == [1]
    finally:
        client.portal.call(first.stop)


async def test_one_server_follows_a_call_only_once():
    following, started = Following(), []

    async def follow():
        started.append(1)
        await asyncio.sleep(0)

    for _ in range(3):
        following.start("c1", follow)
    following.start("c2", follow)
    await asyncio.sleep(0.01)
    assert len(started) == 2
    # That one is over, so after a problem it can start again.
    following.start("c1", follow)
    await asyncio.sleep(0.01)
    assert len(started) == 3


def test_a_slow_judge_doesnt_hide_their_words(client, line, clock, monkeypatch):
    async def thinking(*_):
        await asyncio.sleep(60)

    monkeypatch.setattr(tasks_api, "judge_reply", thinking)
    line.result = Ended(CallResult.CONNECTED, HERS)
    task = called(client)
    until(lambda: look(client, task)["calls"][0]["replied_at"])
    clock["now"] = NOW + timedelta(minutes=1)
    assert look(client, task)["calls"][0]["reply"] == HERS


def test_their_answer_counts_for_the_minute_it_came_in(client, settings, line, clock):
    settings.live_per_minute = 1
    asked = {"question": "Kal 6 baje?", "reply": HERS, "planned_for": "2026-12-29T18:00"}
    task = called(client)
    # The limit of the minute in which we called is used up.
    assert [client.post("/api/verdict", json=asked).status_code for _ in range(2)] == [200, 429]
    clock["now"] = NOW + timedelta(minutes=1)
    line.result = Ended(CallResult.CONNECTED, HERS)
    assert over(client, task)["status"] == "confirmed"


def test_after_a_restart_the_open_page_brings_us_back(client, line):
    task = called(client)
    client.portal.call(app.state.following.stop)
    line.result = Ended(CallResult.CONNECTED, HERS)
    before = line.asked
    time.sleep(0.05)
    assert (line.asked, look(client, task)["status"]) == (before, "calling")
    ask(client, task)
    assert over(client, task)["status"] == "confirmed"


def test_a_problem_halfway_doesnt_lose_the_call(client, line):
    line.breaks = [RuntimeError("surprise"), RuntimeError("and another")]
    line.result = Ended(CallResult.CONNECTED, HERS)
    assert over(client, called(client))["status"] == "confirmed"
    assert line.breaks == []


def test_four_calls_a_day_are_enough_for_anyone(client, line, clock):
    # Their phone never rang, so this one doesn't count.
    line.fails = NotPlaced()
    called(client)
    line.fails = None
    line.result = Ended(CallResult.NO_ANSWER)
    for _ in range(4):
        over(client, called(client))
    refused = new_call(client)
    wanted = "I already called Asha 4 times today. Please call them yourself."
    assert (refused.status_code, refused.json()["error"]) == (409, wanted)
    assert len(line.rang) == 5

    clock["now"] = NOW.replace(hour=8) + timedelta(days=1)
    assert new_call(client).status_code == 200


def test_the_owner_can_change_how_many(client, settings, line):
    settings.calls_per_day = 1
    line.fails = Unsure()  # It may have rung, so it counts.
    called(client)
    assert (new_call(client).status_code, len(line.rang)) == (409, 1)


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
