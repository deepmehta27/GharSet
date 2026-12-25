from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent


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

    # Safe by default: real calls need an explicit DEMO_MODE=false.
    demo_mode: bool = True


@lru_cache
def get_settings() -> Settings:
    return Settings()
