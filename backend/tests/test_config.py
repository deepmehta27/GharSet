import pytest
from fastapi.testclient import TestClient

from app import main
from app.config import Settings, WrongSettings

BOTH = {"sarvam_api_key": "fake-key", "database_url": "postgresql://app:fake@db/x"}


def make(**values) -> Settings:
    return Settings(_env_file=None, **values)


@pytest.mark.parametrize("missing", BOTH)
def test_the_public_site_does_not_start_half_set_up(missing, monkeypatch):
    settings = make(**{**BOTH, missing: ""}, vercel_env="production")
    monkeypatch.setattr(main, "get_settings", lambda: settings)

    with pytest.raises(WrongSettings, match="needs both"), TestClient(main.app):
        pass


def test_the_owners_login_stays_off_the_public_site(monkeypatch):
    settings = make(**BOTH, vercel_env="production")
    settings.check_public_site()

    monkeypatch.setenv("DATABASE_OWNER_URL", "postgresql://owner:fake@db/x")
    with pytest.raises(WrongSettings, match="owner"):
        settings.check_public_site()


def test_vercel_says_which_site_is_public(monkeypatch):
    monkeypatch.setenv("VERCEL_ENV", "production")

    with pytest.raises(WrongSettings):
        make().check_public_site()


@pytest.mark.parametrize("where", ["", "preview", "development"])
def test_everywhere_else_it_runs_without_settings(where):
    make(vercel_env=where).check_public_site()


REAL = {
    "demo_mode": False,
    "database_url": "postgresql://gharset_app:fake@db/x",
    "voice_agents_key": "fake-key",
    "voice_agents_org": "org",
    "voice_agents_workspace": "ws",
    "voice_agents_agent": "agent",
    "voice_agents_connection": "line",
    "voice_agents_number": "+910000000001",
    "owner_name": "Dev",
    "helper_name": "Asha",
    "helper_phone": "+910000000002",
}


@pytest.mark.parametrize("missing", [name for name in REAL if name != "demo_mode"])
def test_real_calls_need_every_setting(missing):
    make(**REAL).check_real_calls()
    with pytest.raises(WrongSettings, match=missing.upper()):
        make(**REAL | {missing: " "}).check_real_calls()


@pytest.mark.parametrize("number", ["0000000002", "+91 00000 00002", "+9100000000021", "+1 555"])
def test_a_phone_number_has_to_be_complete(number):
    with pytest.raises(WrongSettings, match="HELPER_PHONE has to be") as error:
        make(**REAL | {"helper_phone": number}).check_real_calls()
    assert number not in str(error.value)


@pytest.mark.parametrize("where", ["production", "preview", "development"])
@pytest.mark.parametrize("settings", [REAL, {"helper_phone": "+910000000002"}])
def test_vercel_can_never_call_anyone(where, settings, monkeypatch):
    monkeypatch.setattr(main, "get_settings", lambda: make(**settings, vercel_env=where))
    with pytest.raises(WrongSettings, match="your own computer"), TestClient(main.app):
        pass


def test_the_demo_needs_no_phone():
    make().check_real_calls()
