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
