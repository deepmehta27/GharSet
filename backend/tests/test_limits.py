import pytest
from fastapi.testclient import TestClient
from psycopg import OperationalError

from app import main
from app.config import Settings, get_settings
from app.demo import SAMPLE_REQUEST
from app.limits import fingerprint
from app.main import app
from app.sarvam import get_sarvam
from app.when import now_ist

NO = {"confirmed": 0.02, "declined": 0.95, "unclear": 0.03}
REPLY = {"question": "Kal 6 baje?", "reply": "Nahi", "planned_for": "2026-12-26T18:00"}


@pytest.fixture
def client(settings, monkeypatch, fake_sarvam):
    sarvam, fake = fake_sarvam(answer=NO)
    monkeypatch.setattr(main, "get_settings", lambda: settings)
    now = now_ist()  # Stop the clock, so a new minute can't start in the middle of a test.
    app.dependency_overrides = {
        get_settings: lambda: settings,
        get_sarvam: lambda: sarvam,
        now_ist: lambda: now,
    }
    with TestClient(app) as client:
        client.paid = lambda: len(fake.decision_requests) + len(fake.chat_requests)
        yield client
    app.dependency_overrides = {}


def ask(client, visitor="203.0.113.7"):
    return client.post("/api/verdict", json=REPLY, headers={"X-Visitor": visitor})


def test_one_visitor_can_use_up_only_their_own_tries(client, settings):
    settings.live_per_day = 2
    assert [ask(client).status_code for _ in range(4)] == [200, 200, 429, 429]
    assert client.paid() == 2
    assert "sample request" in ask(client).json()["error"]
    assert ask(client, visitor="203.0.113.8").status_code == 200


def test_a_blocked_visitor_does_not_use_up_everyones_tries(client, settings):
    settings.live_per_day, settings.live_per_day_for_everyone = 1, 2
    for _ in range(5):
        ask(client)
    assert ask(client, visitor="203.0.113.8").status_code == 200
    assert ask(client, visitor="203.0.113.9").status_code == 429
    assert client.paid() == 2


def test_the_sample_still_works_after_the_limit(client, settings):
    settings.live_per_day = 0
    plan = client.post("/api/plans", json={"text": SAMPLE_REQUEST})
    assert (plan.status_code, plan.json()["jobs"][0]["saved"], client.paid()) == (200, True, 0)


def test_too_many_changes_in_a_minute(client, settings):
    settings.changes_per_minute = 3
    codes = [client.post("/api/tasks/x/actions", json={}).status_code for _ in range(5)]
    assert codes[-1] == 429


def test_no_counting_means_no_live_requests(client, monkeypatch):
    async def broken(*args):
        raise OperationalError("could not connect to secret-server")

    monkeypatch.setattr(app.state.store, "count_uses", broken)
    response = ask(client)
    assert (response.status_code, client.paid()) == (503, 0)
    assert "secret-server" not in response.text


def test_the_fingerprint_hides_the_address():
    ours = Settings(_env_file=None, sarvam_api_key="ours")
    theirs = Settings(_env_file=None, sarvam_api_key="theirs")
    code = fingerprint("203.0.113.7", ours)
    assert "203.0.113.7" not in code
    assert code == fingerprint("::ffff:203.0.113.7", ours)
    assert code != fingerprint("203.0.113.8", ours)
    assert code != fingerprint("203.0.113.7", theirs)
    # One home has many IPv6 addresses.
    assert fingerprint("2001:db8:1:2::1", ours) == fingerprint("2001:db8:1:2:ffff::9", ours)
    assert fingerprint("2001:db8:1:2::1", ours) != fingerprint("2001:db8:1:3::1", ours)
    assert fingerprint("not an address", ours) == "unknown"
