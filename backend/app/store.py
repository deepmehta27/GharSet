"""Where tasks live: Postgres if there is a DATABASE_URL, otherwise this program's memory.

`change` is the important one. While one request is changing a task, no other request can, so a
double tap or a repeated call result can never act on old information. If a step is refused
halfway, nothing is saved.

The tables are made by app/setup_database.py, because the app's own login isn't allowed to.
"""

import asyncio
import logging
from collections import OrderedDict
from collections.abc import AsyncIterator
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from datetime import datetime
from typing import Protocol

from psycopg import Error
from psycopg.types.json import Jsonb
from psycopg_pool import AsyncConnectionPool

from app.household import Helper
from app.task import Task

log = logging.getLogger("gharset.store")

# Often enough to keep our promise, rare enough to let a sleeping database sleep.
FORGET_EVERY_SECONDS = 6 * 60 * 60
# People type real things into a demo, and in a real call a real person said them. Don't keep them.
FORGET = """
DELETE FROM tasks WHERE updated_at < now() - interval '7 days';
DELETE FROM uses WHERE until < now();
"""


class TaskNotFound(Exception):
    pass


class UnsafeDatabase(Exception):
    """The app must not start with this database login. The message says how to fix it."""


class Store(Protocol):
    async def add(self, task: Task) -> Task:
        """Save a new task. If this id was saved before, return that task and change nothing."""

    async def get(self, task_id: str) -> Task: ...

    def change(self, task_id: str) -> AbstractAsyncContextManager[Task]:
        """Lock the task, let the caller change it, then save it."""

    async def count_uses(self, names: list[str], until: datetime, amount: int = 1) -> list[int]:
        """Add to each counter and return the new totals. They are forgotten after `until`."""

    async def stop_calling(self, helper: Helper) -> None:
        """The helper asked for no more calls. This is kept for good."""

    async def not_to_call(self, household_id: str) -> set[str]: ...


class MemoryStore:
    """Everything is gone after a restart. Fine for trying GharSet on one computer.

    Nothing here waits in the middle of a change, so requests can't overlap.
    """

    MAX_TASKS = 1000
    MAX_COUNTERS = 10_000

    def __init__(self) -> None:
        self._tasks: OrderedDict[str, Task] = OrderedDict()
        self._uses: OrderedDict[str, int] = OrderedDict()
        self._not_to_call: set[tuple[str, str]] = set()

    async def add(self, task: Task) -> Task:
        if task.id not in self._tasks:
            self._save(task)
        return self._read(task.id)

    async def get(self, task_id: str) -> Task:
        return self._read(task_id)

    @asynccontextmanager
    async def change(self, task_id: str) -> AsyncIterator[Task]:
        task = self._read(task_id)
        yield task
        self._save(task)

    async def count_uses(self, names: list[str], until: datetime, amount: int = 1) -> list[int]:
        for name in names:
            self._uses[name] = self._uses.get(name, 0) + amount
            self._uses.move_to_end(name)
        while len(self._uses) > self.MAX_COUNTERS:
            self._uses.popitem(last=False)
        return [self._uses[name] for name in names]

    async def stop_calling(self, helper: Helper) -> None:
        self._not_to_call.add((helper.household_id, helper.id))

    async def not_to_call(self, household_id: str) -> set[str]:
        return {helper for household, helper in self._not_to_call if household == household_id}

    def _read(self, task_id: str) -> Task:
        if task_id not in self._tasks:
            raise TaskNotFound
        return self._tasks[task_id].model_copy(deep=True)

    def _save(self, task: Task) -> None:
        self._tasks[task.id] = task.model_copy(deep=True)
        self._tasks.move_to_end(task.id)
        while len(self._tasks) > self.MAX_TASKS:
            self._tasks.popitem(last=False)


class PostgresStore:
    def __init__(self, pool: AsyncConnectionPool) -> None:
        self._pool = pool

    async def add(self, task: Task) -> Task:
        async with self._pool.connection() as db:
            await db.execute(
                "INSERT INTO tasks (id, data) VALUES (%s, %s) ON CONFLICT DO NOTHING",
                (task.id, _to_json(task)),
            )
            rows = await db.execute("SELECT data FROM tasks WHERE id = %s", (task.id,))
            return _to_task(await rows.fetchone())

    async def get(self, task_id: str) -> Task:
        async with self._pool.connection() as db:
            rows = await db.execute("SELECT data FROM tasks WHERE id = %s", (task_id,))
            return _to_task(await rows.fetchone())

    @asynccontextmanager
    async def change(self, task_id: str) -> AsyncIterator[Task]:
        # `connection()` saves at the end, or undoes everything if there was an error.
        async with self._pool.connection() as db:
            rows = await db.execute("SELECT data FROM tasks WHERE id = %s FOR UPDATE", (task_id,))
            task = _to_task(await rows.fetchone())
            yield task
            await db.execute(
                "UPDATE tasks SET data = %s, updated_at = now() WHERE id = %s",
                (_to_json(task), task_id),
            )

    async def count_uses(self, names: list[str], until: datetime, amount: int = 1) -> list[int]:
        # Always in the same order, so two requests can't wait for each other forever.
        async with self._pool.connection() as db:
            rows = await db.execute(
                "INSERT INTO uses (name, uses, until) "
                "SELECT name, %s, %s FROM unnest(%s::text[]) AS name ORDER BY name "
                "ON CONFLICT (name) DO UPDATE SET uses = uses.uses + EXCLUDED.uses "
                "RETURNING name, uses",
                (amount, until, names),
            )
            totals = dict(await rows.fetchall())
        return [totals[name] for name in names]

    async def stop_calling(self, helper: Helper) -> None:
        async with self._pool.connection() as db:
            await db.execute(
                "INSERT INTO do_not_call (household_id, helper_id) VALUES (%s, %s) "
                "ON CONFLICT DO NOTHING",
                (helper.household_id, helper.id),
            )

    async def not_to_call(self, household_id: str) -> set[str]:
        async with self._pool.connection() as db:
            rows = await db.execute(
                "SELECT helper_id FROM do_not_call WHERE household_id = %s", (household_id,)
            )
            return {row[0] for row in await rows.fetchall()}


@asynccontextmanager
async def open_store(database_url: str) -> AsyncIterator[Store]:
    if not database_url:
        yield MemoryStore()
        return

    async def check(db) -> None:
        try:
            await AsyncConnectionPool.check_connection(db)
        except Error:
            # The others probably died with it. Trying them one by one would take too long.
            await pool.drain()
            raise

    pool = AsyncConnectionPool(
        database_url,
        min_size=1,
        max_size=5,
        timeout=10,
        open=False,
        # A database that went to sleep closes its connections. Check before using one.
        check=check,
        kwargs={
            # Neon's pooled address gives every transaction another connection, so prepare nothing.
            "prepare_threshold": None,
            "connect_timeout": 10,
            # Hosts pause a quiet server, and its connections can die without a word. Without this
            # the check above waits for minutes. In milliseconds.
            "tcp_user_timeout": 3000,
        },
    )
    async with pool:
        await pool.wait(timeout=30)
        async with pool.connection() as db:
            await _check_login(db)
            await db.execute(FORGET)
        forgetting = asyncio.create_task(_keep_forgetting(pool))
        try:
            yield PostgresStore(pool)
        finally:
            forgetting.cancel()


async def _keep_forgetting(pool: AsyncConnectionPool) -> None:
    """A server can run for weeks, so once at the start isn't enough."""
    while True:
        await asyncio.sleep(FORGET_EVERY_SECONDS)
        try:
            async with pool.connection() as db:
                await db.execute(FORGET)
        except Error as error:
            log.warning("Could not delete old tasks: %s", type(error).__name__)


async def _check_login(db) -> None:
    rows = await db.execute("SELECT to_regclass('do_not_call') IS NOT NULL")
    if not (await rows.fetchone())[0]:
        raise UnsafeDatabase("The database has no tables yet. Run app.setup_database first.")
    rows = await db.execute(
        "SELECT has_table_privilege('do_not_call', 'DELETE')"
        " OR has_schema_privilege('public', 'CREATE')"
    )
    if (await rows.fetchone())[0]:
        raise UnsafeDatabase(
            "DATABASE_URL uses a login that can do too much, probably the owner's. "
            "Give the app its own limited login. The README shows how."
        )


def _to_json(task: Task) -> Jsonb:
    return Jsonb(task.model_dump(mode="json"))


def _to_task(row: tuple | None) -> Task:
    if row is None:
        raise TaskNotFound
    return Task.model_validate(row[0])
