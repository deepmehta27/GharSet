"""Make the tables and the app's own limited database login. Safe to run every time.

    uv run python -m app.setup_database

It needs two addresses:
- DATABASE_OWNER_URL, the owner's login. Only this file ever uses it.
- DATABASE_URL, the login the app will use. It is created here, with the password in the address.

The app's login can read and write tasks, but it can't create tables, and it can never take
someone off the "don't call me again" list.
"""

import sys

import psycopg
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict
from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.config import BACKEND_DIR

TABLES = """
CREATE TABLE IF NOT EXISTS tasks (
    id text PRIMARY KEY,
    data jsonb NOT NULL,
    updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS do_not_call (
    household_id text NOT NULL,
    helper_id text NOT NULL,
    since timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (household_id, helper_id)
);
CREATE TABLE IF NOT EXISTS uses (
    name text PRIMARY KEY,
    uses integer NOT NULL,
    until timestamptz NOT NULL
);
"""

LIMITS = """
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
REVOKE ALL ON tasks, do_not_call, uses FROM {app};
GRANT USAGE ON SCHEMA public TO {app};
GRANT SELECT, INSERT, UPDATE, DELETE ON tasks, uses TO {app};
GRANT SELECT, INSERT ON do_not_call TO {app};
"""


class SetupSettings(BaseSettings):
    # The owner's address has a file of its own, so the app never even sees it.
    model_config = SettingsConfigDict(
        env_file=(BACKEND_DIR / ".env", BACKEND_DIR / ".env.owner"), extra="ignore"
    )
    database_url: SecretStr = SecretStr("")
    database_owner_url: SecretStr = SecretStr("")


def set_up(owner_url: str, app_url: str) -> None:
    app = conninfo_to_dict(app_url)
    name, password = app.get("user"), app.get("password")
    if not name or not password:
        raise ValueError("DATABASE_URL needs a name and a password for the app's own login.")
    if name == conninfo_to_dict(owner_url).get("user"):
        raise ValueError(
            "DATABASE_URL still uses the owner's login. Replace the name with gharset_app and the "
            "password with a new long one. The README shows how."
        )
    login = sql.Identifier(name)
    with psycopg.connect(owner_url, connect_timeout=15, prepare_threshold=None) as db:
        # Two of these can start at the same moment. Let them take turns.
        db.execute("SELECT pg_advisory_xact_lock(20261225)")
        db.execute(TABLES)
        if not db.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (name,)).fetchone():
            db.execute(sql.SQL("CREATE ROLE {} LOGIN").format(login))
        db.execute(sql.SQL("ALTER ROLE {} PASSWORD {}").format(login, sql.Literal(password)))
        db.execute(sql.SQL(LIMITS).format(app=login))


def main() -> int:
    settings = SetupSettings()
    owner_url = settings.database_owner_url.get_secret_value()
    app_url = settings.database_url.get_secret_value()
    if not owner_url or not app_url:
        print("No database to set up. Without DATABASE_URL, tasks are kept in memory.")
        return 0
    try:
        set_up(owner_url, app_url)
    except (ValueError, psycopg.Error) as error:
        # Never print the addresses. They have passwords in them.
        print(f"Could not set up the database: {error}", file=sys.stderr)
        return 1
    print("The database is ready.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
