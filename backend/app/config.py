import os
import re
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.household import Language

BACKEND_DIR = Path(__file__).resolve().parent.parent


# Without all of these, no real call.
FOR_REAL_CALLS = [
    # In memory, "don't call me again" would be forgotten after a restart.
    "database_url",
    "voice_agents_key",
    "voice_agents_org",
    "voice_agents_workspace",
    "voice_agents_agent",
    "voice_agents_connection",
    "voice_agents_number",
    "owner_name",
    "helper_name",
    "helper_phone",
]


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

    # Sarvam Voice Agents. The README says where to find these.
    voice_agents_key: SecretStr = SecretStr("")
    voice_agents_org: str = ""
    voice_agents_workspace: str = ""
    voice_agents_agent: str = ""
    voice_agents_version: int = 1
    voice_agents_connection: str = ""
    # The rented number. The helper sees it when their phone rings.
    voice_agents_number: str = ""

    # Who calls, and the one real helper.
    owner_name: str = ""
    helper_name: str = ""
    helper_role: Literal["cook", "maid", "driver"] = "cook"
    helper_language: Language = Language.HINDI
    helper_phone: SecretStr = SecretStr("")
    # Only after they said themselves that these calls are fine.
    helper_agreed: bool = False
    # Real calls to one helper in one day, for everything you ask them together.
    calls_per_day: int = Field(default=4, ge=1)

    def check_real_calls(self) -> None:
        """A real phone only rings from the owner's own computer, and only if nothing is missing."""
        if self.vercel_env and (not self.demo_mode or self.helper_phone.get_secret_value()):
            raise WrongSettings(
                "Real calls only work on your own computer. Here, leave DEMO_MODE and HELPER_PHONE out."
            )
        if self.demo_mode:
            return
        values = {name: getattr(self, name) for name in FOR_REAL_CALLS}
        values |= {k: v.get_secret_value() for k, v in values.items() if isinstance(v, SecretStr)}
        if missing := [name.upper() for name, value in values.items() if not value.strip()]:
            raise WrongSettings(f"For real calls, also fill in: {', '.join(missing)}.")
        for name in ("helper_phone", "voice_agents_number"):
            if not re.fullmatch(r"\+91[0-9]{10}", values[name]):
                raise WrongSettings(f"{name.upper()} has to be +91 and ten digits, without spaces.")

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
