import asyncio
import json
from concurrent.futures import CancelledError
from datetime import datetime, timedelta
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from psycopg import OperationalError

from app import main, tasks_api
from app.config import get_settings
from app.demo import HOUSE_REQUEST, SAMPLE_REQUEST, saved_verdict, scripted_reply
from app.household import DEMO_HELPERS
from app.main import app
from app.phrases import PHRASES, opening_line
from app.sarvam import Sarvam, SarvamError, get_sarvam
from app.when import IST, now_ist

NOW = datetime(2026, 12, 25, 18, 0, tzinfo=IST)
PLAN = {"helper_id": "h1", "day": "2026-12-26", "arrive_at": "18:00", "occasion": "dinner"}
NO = {"confirmed": 0.02, "declined": 0.95, "unclear": 0.03}
SIX = json.dumps({"hour": 6, "minute": None, "period": "not_stated", "day": "not_stated"})


@pytest.fixture
def client(settings, monkeypatch):
    monkeypatch.setattr(main, "get_settings", lambda: settings)
    app.dependency_overrides = {
        now_ist: lambda: NOW,
        get_settings: lambda: settings,
        get_sarvam: lambda: Sarvam(None),  # No key, so Sarvam can't be reached.
    }
    with TestClient(app) as client:
        yield client
    app.dependency_overrides = {}


def press(client, task, action):
    body = {"action": action, "version": task["version"]}
    return client.post(f"/api/tasks/{task['id']}/actions", json=body)


def simulate(client, task, **body):
    call_id = task["calls"][-1]["id"]
    return client.post(f"/api/tasks/{task['id']}/calls/{call_id}/simulate", json=body)


def test_the_whole_story_works_without_a_key_and_says_the_answers_are_saved(client):
    task = client.post("/api/tasks", json=PLAN).json()
    task = press(client, task, "call").json()
    assert task["calls"][0]["simulated"] is True
    assert "AI" in task["calls"][0]["question"]

    task = simulate(client, task).json()
    assert task["headline"] == "Sunita can't come. Call Rekha, your backup?"
    assert task["calls"][0]["verdict"]["saved"] is True

    task = press(client, task, "call_backup").json()
    task = simulate(client, task).json()
    assert task["headline"] == "Dinner sorted. Rekha, 6 PM, confirmed."
    assert client.get(f"/api/tasks/{task['id']}").json() == task


def test_a_typed_reply_is_judged_live_once(client, fake_sarvam):
    sarvam, fake = fake_sarvam(answer=NO, chat=SIX)
    app.dependency_overrides[get_sarvam] = lambda: sarvam
    task = client.post("/api/tasks", json=PLAN).json()
    task = press(client, task, "call").json()
    first = simulate(client, task, reply="Kal nahi hoga").json()
    again = simulate(client, task, reply="Kal nahi hoga").json()
    assert first == again
    assert first["calls"][0]["verdict"]["saved"] is False
    assert len(fake.decision_requests) == 1


def test_a_typed_reply_is_never_given_a_saved_answer(client):
    task = client.post("/api/tasks", json=PLAN).json()
    task = press(client, task, "call").json()
    assert simulate(client, task, reply="Haan").status_code == 503
    # The call is still open, so they can try again.
    after = client.get(f"/api/tasks/{task['id']}").json()
    assert (after["status"], after["calls"][0]["reply"]) == ("calling", None)


def test_no_answer(client):
    task = client.post("/api/tasks", json=PLAN).json()
    task = press(client, task, "call").json()
    task = simulate(client, task, result="no_answer").json()
    assert task["headline"] == "Sunita didn't pick up."


def test_a_double_tap_is_refused_in_plain_words(client):
    task = client.post("/api/tasks", json=PLAN).json()
    assert press(client, task, "call").status_code == 200
    second = press(client, task, "call")
    assert second.status_code == 409
    assert second.json() == {"error": "Something changed since you looked. Please check again."}
    assert len(client.get(f"/api/tasks/{task['id']}").json()["calls"]) == 1


def test_a_plan_that_is_sent_twice_is_one_task(client):
    # The app never heard back after "Call Sunita", so it sends the same approval again.
    plan = PLAN | {"id": str(uuid4())}
    task = client.post("/api/tasks", json=plan).json()
    calling = press(client, task, "call").json()
    assert client.post("/api/tasks", json=plan).json() == calling
    assert len(calling["calls"]) == 1


def test_a_reply_the_server_forgot_can_be_sent_again(client, fake_sarvam):
    # The server stopped while judging. The call must not hang forever.
    sarvam, fake = fake_sarvam(answer=NO, chat=SIX)
    app.dependency_overrides[get_sarvam] = lambda: sarvam
    task = client.post("/api/tasks", json=PLAN).json()
    task = press(client, task, "call").json()

    async def stopped(*args):
        raise asyncio.CancelledError

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(tasks_api, "judge_reply", stopped)
        patch.setattr(tasks_api, "give_reply_back", stopped)
        with pytest.raises((asyncio.CancelledError, CancelledError)):
            simulate(client, task, reply="Kal nahi hoga")

    waiting = simulate(client, task, reply="Kal nahi hoga").json()
    assert (waiting["status"], len(fake.decision_requests)) == ("calling", 0)
    open_reply = client.get(f"/api/tasks/{task['id']}").json()["calls"][0]["reply"]
    assert open_reply == "Kal nahi hoga"
    app.dependency_overrides[now_ist] = lambda: NOW + timedelta(seconds=25)
    assert client.get(f"/api/tasks/{task['id']}").json()["calls"][0]["reply"] is None
    done = simulate(client, task, reply="Kal nahi hoga").json()
    assert done["calls"][0]["verdict"]["outcome"] == "declined"


def test_a_slow_judge_keeps_its_place(client, monkeypatch):
    # Judging takes longer than the quiet limit, but the server keeps saying it is still there.
    seen = []

    async def slow(*args):
        for _ in range(4):
            await asyncio.sleep(0.05)
            seen.append((await app.state.store.get(task["id"])).calls[0].replied_at)
        raise SarvamError("Too slow")

    monkeypatch.setattr(tasks_api, "judge_reply", slow)
    monkeypatch.setattr(tasks_api, "STILL_HERE_SECONDS", 0.03)
    task = client.post("/api/tasks", json=PLAN).json()
    task = press(client, task, "call").json()
    assert simulate(client, task, reply="Nahi").status_code == 503
    assert seen == sorted(seen) and len(set(seen)) >= 3


def test_one_failed_write_does_not_make_the_judge_look_gone(client, monkeypatch):
    store = app.state.store
    working, seen, failed = store.change, [], []

    async def slow(*args):
        def fails_once(task_id):
            monkeypatch.setattr(store, "change", working)
            failed.append(task_id)
            raise OperationalError("away for a moment")

        monkeypatch.setattr(store, "change", fails_once)
        for _ in range(4):
            await asyncio.sleep(0.05)
            seen.append((await store.get(task["id"])).calls[0].replied_at)
        raise SarvamError("Too slow")

    monkeypatch.setattr(tasks_api, "judge_reply", slow)
    monkeypatch.setattr(tasks_api, "STILL_HERE_SECONDS", 0.03)
    task = client.post("/api/tasks", json=PLAN).json()
    task = press(client, task, "call").json()
    assert simulate(client, task, reply="Nahi").status_code == 503
    assert len(failed) == 1 and len(set(seen)) >= 2


def test_sarvam_that_never_answers_does_not_hold_the_call(client, monkeypatch):
    async def forever(*args):
        await asyncio.sleep(3)

    monkeypatch.setattr(tasks_api, "judge_reply", forever)
    monkeypatch.setattr(tasks_api, "JUDGE_SECONDS", 0.05)
    task = client.post("/api/tasks", json=PLAN).json()
    task = press(client, task, "call").json()
    slow = simulate(client, task, reply="Nahi")
    assert (slow.status_code, "too long" in slow.json()["error"]) == (503, True)
    assert client.get(f"/api/tasks/{task['id']}").json()["calls"][0]["reply"] is None
    # The scripted answer still works, with its saved result.
    assert simulate(client, task).json()["calls"][0]["verdict"]["saved"] is True


def test_hidden_null_characters_do_no_harm(client, fake_sarvam):
    app.dependency_overrides[get_sarvam] = lambda: fake_sarvam(answer=NO, chat=SIX)[0]
    plan = PLAN | {"occasion": "din\0ner", "message": "\0", "helper_id": "h1\0"}
    task = client.post("/api/tasks", json=plan).json()
    assert (task["occasion"], task["message"]) == ("dinner", "")
    task = press(client, task, "call").json()
    assert simulate(client, task, reply="\0").status_code == 422
    done = simulate(client, task, reply="Na\0hi").json()
    assert (done["calls"][0]["reply"], done["status"]) == ("Nahi", "awaiting_backup_approval")
    assert client.get("/api/tasks/%00").status_code in (404, 422)


def test_half_an_emoji_does_no_harm(client):
    # Cutting a long text can leave half of an emoji behind.
    plan = json.dumps(PLAN | {"occasion": "dinner \ud83c", "message": "\ud83c"})
    headers = {"Content-Type": "application/json"}
    task = client.post("/api/tasks", content=plan, headers=headers)
    assert (task.status_code, task.json()["occasion"]) == (201, "dinner ")
    broken = json.dumps(PLAN | {"day": "\ud83c"})
    refused = client.post("/api/tasks", content=broken, headers=headers)
    assert (refused.status_code, "error" in refused.json()) == (422, True)


def test_real_mode_does_not_pretend(client, settings):
    settings.demo_mode = False
    settings.helper_name = "Asha"
    # The made-up helpers are gone. Nobody can call Sunita as if she were real.
    assert [helper["name"] for helper in client.get("/api/helpers").json()] == ["Asha"]
    response = client.post("/api/tasks", json=PLAN)
    assert response.status_code == 409
    assert response.json()["error"] == "That helper is not in your list."


def test_unknown_task(client):
    assert client.get("/api/tasks/nope").status_code == 404


def test_the_language_you_pick_stays_for_the_second_call_but_not_for_the_backup(client):
    task = client.post("/api/tasks", json=PLAN | {"language": "Tamil"}).json()
    assert task["headline"] == "Call Sunita in Tamil?"
    task = press(client, task, "call").json()
    task = simulate(client, task, result="no_answer").json()
    task = press(client, task, "call_again").json()
    assert [call["helper"]["language"] for call in task["calls"]] == ["Tamil", "Tamil"]
    assert all(call["question"].startswith("வணக்கம் Sunita") for call in task["calls"])
    task = simulate(client, task).json()
    assert task["calls"][-1]["reply"].startswith("இல்லைங்க")
    task = press(client, task, "call_backup").json()
    assert task["calls"][-1]["helper"]["language"] == "Hindi"
    # It was only for that plan.
    assert client.post("/api/tasks", json=PLAN).json()["helper"]["language"] == "Marathi"


@pytest.mark.parametrize(
    "change",
    [
        {"arrive_at": "18:00Z"},
        {"people": 0},
        {"day": "soon"},
        {"language": "English"},
        {"language": "Klingon"},
    ],
)
def test_bad_plans_are_refused(client, change):
    assert client.post("/api/tasks", json=PLAN | change).status_code == 422


def test_only_the_sample_requests_have_a_saved_plan(client):
    assert client.post("/api/plans", json={"text": "Rekha ko bulao"}).status_code == 503
    for text in (SAMPLE_REQUEST, f" {SAMPLE_REQUEST}. "):
        [plan] = client.post("/api/plans", json={"text": text}).json()["jobs"]
        assert (plan["helper"]["name"], plan["ready"], plan["saved"]) == ("Sunita", True, True)
    house = client.post("/api/plans", json={"text": f"{HOUSE_REQUEST}."}).json()
    assert [job["helper"]["name"] for job in house["jobs"]] == ["Sunita", "Lakshmi", "Ramesh"]
    assert all(job["ready"] and job["saved"] for job in house["jobs"])
    assert house["notes"] == []


def test_every_demo_helper_can_be_called():
    assert {helper.language for helper in DEMO_HELPERS} < set(PHRASES)


@pytest.mark.parametrize("language", sorted(set(PHRASES) - {"English"}))
def test_the_scripted_story_is_the_same_in_every_language(language):
    six = datetime(2026, 12, 26, 18)
    for helper in DEMO_HELPERS:
        asked = helper.model_copy(update={"language": language})
        text, meaning = scripted_reply(asked, six)
        verdict = saved_verdict(asked, six, NOW.date())
        coming = helper.name != "Sunita"
        assert verdict.outcome == ("confirmed" if coming else "declined")
        assert ("6" in text) == ("6" in meaning) == coming


@pytest.mark.parametrize("language", PHRASES)
def test_the_caller_says_who_and_when_in_every_language(language):
    said = set()
    for days in range(8):
        for hour in range(24):
            when = datetime(2026, 12, 25, hour, 30) + timedelta(days=days)
            line = opening_line(language, "Sunita", "Asha", when, NOW.date())
            assert "AI" in line and "Asha" in line and "Sunita" in line and "{" not in line
            assert f"{hour % 12 or 12}:30" in line
            said.add(line)
    # Another day or time is never the same words.
    assert len(said) == 8 * 24
    assert len(PHRASES[language].weekdays) == 7


@pytest.mark.parametrize(
    ("reply", "buttons"),
    [
        ("हा, मला जमेल.", None),
        ("Haan aa jaungi, thoda late hoga", ["Call Rekha", "OK, 7 PM", "Stop here"]),
        ("Haanji", ["Call Rekha", "OK, 7 PM", "Stop here"]),
    ],
)
def test_a_yes_in_the_second_call_to_the_time_she_offered(client, fake_sarvam, reply, buttons):
    """What happened on a real phone: 6 was no, she offered 7, and then said "हा, मला जमेल".
    Sarvam calls all three a clear yes here. "Late" and a bare yes still don't count."""

    def answers(**kwargs):
        sarvam, _ = fake_sarvam(**kwargs)
        app.dependency_overrides[get_sarvam] = lambda: sarvam

    nothing = {"minute": None, "period": "not_stated", "period_words": None}
    nothing |= {"day": "not_stated", "day_words": None, "time_words": None}
    seven = {**nothing, "hour": 7, "time_words": "7 vajta"}
    fairly = {"confirmed": 0.70, "declined": 0.05, "unclear": 0.25}
    answers(answer=fairly, other_time=0.9, chat=json.dumps(seven))
    task = press(client, client.post("/api/tasks", json=PLAN).json(), "call").json()
    task = simulate(client, task, reply="6 nahi, 7 vajta yete").json()
    assert task["options"][0]["label"] == "Call Sunita again to fix Saturday, 7 PM"

    task = press(client, task, "accept_offer").json()
    yes = {"confirmed": 0.97, "declined": 0.01, "unclear": 0.02}
    answers(answer=yes, chat=json.dumps({**nothing, "hour": None}))
    task = simulate(client, task, reply=reply).json()
    if buttons:
        assert task["status"] != "confirmed"
        assert [option["label"] for option in task["options"]] == buttons
        return
    assert (task["status"], task["headline"]) == (
        "confirmed",
        "Dinner sorted. Sunita, 7 PM, confirmed.",
    )
