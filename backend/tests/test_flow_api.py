import asyncio
import json
from concurrent.futures import CancelledError
from datetime import datetime, timedelta
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app import main, tasks_api
from app.config import get_settings
from app.demo import SAMPLE_REQUEST, SCRIPT
from app.household import DEMO_HELPERS
from app.main import app
from app.phrases import PHRASES, opening_line
from app.sarvam import Sarvam, get_sarvam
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
    app.dependency_overrides[now_ist] = lambda: NOW + timedelta(minutes=4)
    done = simulate(client, task, reply="Kal nahi hoga").json()
    assert done["calls"][0]["verdict"]["outcome"] == "declined"


def test_real_mode_does_not_pretend(client, settings):
    settings.demo_mode = False
    response = client.post("/api/tasks", json=PLAN)
    assert response.status_code == 409
    assert "not connected yet" in response.json()["error"]


def test_unknown_task(client):
    assert client.get("/api/tasks/nope").status_code == 404


@pytest.mark.parametrize("change", [{"arrive_at": "18:00Z"}, {"people": 0}, {"day": "soon"}])
def test_bad_plans_are_refused(client, change):
    assert client.post("/api/tasks", json=PLAN | change).status_code == 422


def test_only_the_sample_request_has_a_saved_plan(client):
    assert client.post("/api/plan", json={"text": "Rekha ko bulao"}).status_code == 503
    for text in (SAMPLE_REQUEST, f" {SAMPLE_REQUEST}. "):
        plan = client.post("/api/plan", json={"text": text}).json()
        assert (plan["helper"]["name"], plan["ready"], plan["saved"]) == ("Sunita", True, True)


def test_every_demo_helper_can_be_called():
    for helper in DEMO_HELPERS:
        assert helper.id in SCRIPT
        for hour in range(24):
            when = datetime(2026, 12, 30, hour, 30)
            line = opening_line(helper.language, helper.name, "Asha", when, NOW.date())
            assert "AI" in line and "Asha" in line and "{" not in line
    assert all(len(words.weekdays) == 7 for words in PHRASES.values())
