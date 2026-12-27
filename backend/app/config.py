import os
from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent


class WrongSettings(Exception):
    pass


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env", extra="ignore")

    # SecretStr keeps the key out of logs and error messages.
    sarvam_api_key: SecretStr = SecretStr("")

    # Postgres, with the app's own limited login. Leave it empty to keep tasks in memory.
    database_url: SecretStr = SecretStr("")

    # Per visitor. People in one office can share an address, so leave some room.
    changes_per_minute: int = 60
    live_per_minute: int = 20
    live_per_day: int = 300
    live_per_day_for_everyone: int = 2000
    # Voice and translation cost far more than text, so they have their own limits, in rupees.
    voice_rupees_per_day: int = 10
    voice_rupees_per_day_for_everyone: int = 70
    # Reading one photo costs a bit more than half a rupee.
    photos_per_day: int = 10
    photos_per_day_for_everyone: int = 50

    # Set by Vercel itself. "production" is the public site.
    vercel_env: str = ""

    # Safe by default: real calls need an explicit DEMO_MODE=false.
    demo_mode: bool = True

    def check_public_site(self) -> None:
        """The public site must not run half set up, for example forgetting who said "don't call"."""
        if self.vercel_env != "production":
            return
        if not self.sarvam_api_key.get_secret_value() or not self.database_url.get_secret_value():
            raise WrongSettings("The public site needs both SARVAM_API_KEY and DATABASE_URL.")
        if os.environ.get("DATABASE_OWNER_URL"):
            raise WrongSettings(
                "Remove DATABASE_OWNER_URL. The owner's login stays off the server."
            )


@lru_cache
def get_settings() -> Settings:
    return Settings()
