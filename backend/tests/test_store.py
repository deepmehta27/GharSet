import asyncio
from datetime import date, datetime, time, timedelta

import psycopg
import pytest
from psycopg import errors
from psycopg_pool import AsyncConnectionPool

from app import store as store_module
from app.household import DEMO_HELPERS
from app.setup_database import set_up
from app.store import TaskNotFound, UnsafeDatabase, open_store
from app.task import Task
from app.when import now_ist
from tests.conftest import OWNER_URL

SUNITA = DEMO_HELPERS[0]


def a_task(**details) -> Task:
    plan = {"day": date(2026, 12, 26), "arrive_at": time(18), "occasion": "dinner"}
    return Task(simulated=True, helper=SUNITA, **plan | details)


@pytest.fixture
async def store(settings):
    async with open_store(settings.database_url.get_secret_value()) as store:
        yield store


async def test_a_task_comes_back_the_same(store):
    task = a_task()
    await store.add(task)
    assert await store.get(task.id) == task


async def test_adding_the_same_id_again_changes_nothing(store):
    task = a_task()
    await store.add(task)
    assert (await store.add(a_task(id=task.id, occasion="lunch"))).occasion == "dinner"


async def test_an_unknown_task(store):
    with pytest.raises(TaskNotFound):
        await store.get("nope")
    with pytest.raises(TaskNotFound):
        async with store.change("nope"):
            pass


async def test_a_refused_change_saves_nothing(store):
    task = await store.add(a_task())
    with pytest.raises(ValueError):
        async with store.change(task.id) as changed:
            changed.people = 4
            raise ValueError
    assert (await store.get(task.id)).people is None


async def test_changes_to_one_task_take_turns(store):
    task = await store.add(a_task(people=1))

    async def one_more():
        async with store.change(task.id) as changed:
            changed.people += 1

    await asyncio.gather(*[one_more() for _ in range(20)])
    assert (await store.get(task.id)).people == 21


async def test_counters_never_miss_a_use(store):
    until = now_ist() + timedelta(days=1)
    totals = await asyncio.gather(*[store.count_uses(["b", "a"], until) for _ in range(20)])
    assert sorted(totals) == [[n, n] for n in range(1, 21)]
    assert await store.count_uses(["a", "c"], until) == [21, 1]


async def test_do_not_call_is_kept_per_home(store):
    await store.stop_calling(SUNITA)
    await store.stop_calling(SUNITA)
    assert await store.not_to_call(SUNITA.household_id) == {SUNITA.id}
    assert await store.not_to_call("another home") == set()


@pytest.mark.parametrize("simulated", [True, False])
async def test_postgres_keeps_tasks_and_forgets_old_ones(app_url, owner_db, simulated):
    task, old = a_task(), a_task().model_copy(update={"simulated": simulated})
    async with open_store(app_url) as store:
        await store.add(task)
        await store.add(old)
        await store.stop_calling(SUNITA)
    owner_db.execute(
        "UPDATE tasks SET updated_at = now() - interval '8 days' WHERE id = %s", (old.id,)
    )
    async with open_store(app_url) as store:
        assert await store.get(task.id) == task
        assert await store.not_to_call(SUNITA.household_id) == {SUNITA.id}
        with pytest.raises(TaskNotFound):
            await store.get(old.id)


async def test_one_dead_connection_clears_out_the_others(app_url, owner_db, monkeypatch):
    dead = []
    check_connection = AsyncConnectionPool.check_connection

    async def counted(db):
        try:
            await check_connection(db)
        except psycopg.Error:
            dead.append(db)
            raise

    monkeypatch.setattr(AsyncConnectionPool, "check_connection", counted)
    async with open_store(app_url) as store:
        task = await store.add(a_task())
        # Hold a few at once, so there really are several.
        connections = [store._pool.connection() for _ in range(5)]
        await asyncio.gather(*(c.__aenter__() for c in connections))
        await asyncio.gather(*(c.__aexit__(None, None, None) for c in connections))
        owner_db.execute(
            "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE usename = 'gharset_app'"
        )

        assert await store.get(task.id) == task
        # In real life each dead one can cost 3 seconds, so one visitor must not meet them all.
        assert len(dead) == 1


async def test_old_demos_are_also_forgotten_while_running(app_url, owner_db, monkeypatch):
    monkeypatch.setattr(store_module, "FORGET_EVERY_SECONDS", 0.05)
    old, new = a_task(), a_task()
    async with open_store(app_url) as store:
        await store.add(old)
        await store.add(new)
        # One failed try must not end the cleaning for good.
        owner_db.execute("REVOKE DELETE ON tasks FROM gharset_app")
        owner_db.execute(
            "UPDATE tasks SET updated_at = now() - interval '8 days' WHERE id = %s", (old.id,)
        )
        await asyncio.sleep(0.2)
        assert (await store.get(old.id)).id == old.id
        owner_db.execute("GRANT DELETE ON tasks TO gharset_app")
        await asyncio.sleep(0.2)
        assert (await store.get(new.id)).id == new.id
        with pytest.raises(TaskNotFound):
            await store.get(old.id)


@pytest.mark.parametrize(
    "not_allowed",
    [
        "DELETE FROM do_not_call",
        "UPDATE do_not_call SET helper_id = 'x'",
        "TRUNCATE do_not_call",
        "DROP TABLE tasks",
        "CREATE TABLE more (id int)",
        "CREATE ROLE another",
    ],
)
def test_the_apps_login_is_limited(app_url, owner_db, not_allowed):
    with psycopg.connect(app_url) as db, pytest.raises(errors.InsufficientPrivilege):
        db.execute(not_allowed)


async def test_the_app_refuses_the_owners_login(app_url):
    with pytest.raises(UnsafeDatabase, match="limited login"):
        async with open_store(OWNER_URL):
            pass


def test_setup_refuses_the_owners_login_for_the_app(app_url):
    with pytest.raises(ValueError, match="owner's login"):
        set_up(OWNER_URL, OWNER_URL)


def test_setup_can_run_again_with_a_new_password(app_url, owner_db):
    new = psycopg.conninfo.make_conninfo(app_url, password="another-one")
    set_up(OWNER_URL, new)
    psycopg.connect(new).close()
    set_up(OWNER_URL, app_url)
    psycopg.connect(app_url).close()


def test_times_survive_the_trip():
    task = a_task()
    assert Task.model_validate(task.model_dump(mode="json")) == task
    assert task.planned_for == datetime(2026, 12, 26, 18)
