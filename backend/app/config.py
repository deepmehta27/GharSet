from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env", extra="ignore")

    # SecretStr keeps the key out of logs and error messages.
    sarvam_api_key: SecretStr = SecretStr("")

    # Safe by default: real calls need an explicit DEMO_MODE=false.
    demo_mode: bool = True


@lru_cache
def get_settings() -> Settings:
    return Settings()
