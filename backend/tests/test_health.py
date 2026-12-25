from fastapi.testclient import TestClient

from app.config import Settings, get_settings
from app.main import app

FAKE_KEY = "fake-key-for-tests"


def make_client(**values) -> TestClient:
    app.dependency_overrides[get_settings] = lambda: Settings(_env_file=None, **values)
    return TestClient(app)


def teardown_function() -> None:
    app.dependency_overrides.clear()


def test_demo_mode_is_on_by_default(monkeypatch):
    monkeypatch.delenv("DEMO_MODE", raising=False)

    body = make_client().get("/health").json()

    assert body["demo_mode"] is True
    assert (body["sarvam_key_set"], body["database_set"]) == (False, False)


def test_health_never_returns_a_secret():
    response = make_client(
        sarvam_api_key=FAKE_KEY, database_url="postgresql://app:fake-password@db/x"
    ).get("/health")

    assert response.json()["sarvam_key_set"] is True
    assert response.json()["database_set"] is True
    assert FAKE_KEY not in response.text
    assert "fake-password" not in response.text
