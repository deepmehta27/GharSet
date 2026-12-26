import pytest
from fastapi.testclient import TestClient

from app.demo import SAMPLE_REQUEST
from app.main import app
from app.sarvam import SarvamError, get_sarvam


@pytest.fixture
def client():
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()


def test_verdict_endpoint(client, fake_sarvam):
    no = {"confirmed": 0.05, "declined": 0.90, "unclear": 0.05}
    app.dependency_overrides[get_sarvam] = lambda: fake_sarvam(answer=no)[0]
    body = {"question": "Kal 6 baje?", "reply": "Nahi", "planned_for": "2026-12-26T18:00"}
    assert client.post("/api/verdict", json=body).json()["outcome"] == "declined"


def test_a_time_in_another_timezone_is_refused(client, fake_sarvam):
    sarvam, fake = fake_sarvam()
    app.dependency_overrides[get_sarvam] = lambda: sarvam
    body = {"question": "Kal 6 baje?", "reply": "Haan", "planned_for": "2026-12-26T18:00Z"}
    assert client.post("/api/verdict", json=body).status_code == 422
    assert fake.decision_requests == []


def test_long_text_is_refused_before_it_costs_anything(client, fake_sarvam):
    sarvam, fake = fake_sarvam()
    app.dependency_overrides[get_sarvam] = lambda: sarvam
    assert client.post("/api/plans", json={"text": "a" * 401}).status_code == 422
    assert fake.chat_requests == []


def test_a_sarvam_problem_becomes_a_plain_message(client):
    def broken():
        raise SarvamError("The Sarvam credits have run out.")

    app.dependency_overrides[get_sarvam] = broken
    response = client.post("/api/plans", json={"text": "Sunita ko bulao"})
    assert response.status_code == 503
    assert response.json() == {"error": "The Sarvam credits have run out."}


def test_a_plan_says_which_language_was_typed(client):
    response = client.post("/api/plans", json={"text": SAMPLE_REQUEST})
    assert response.json()["language"] == "Hindi"
