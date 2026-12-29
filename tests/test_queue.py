import asyncio
from datetime import timedelta

import pytest
from sqlalchemy import func, select, text, update

import app.queue as queue
from app.db import SessionLocal
from app.queue import PermanentError, Task, backlog, enqueue, run_next, task
from tests.conftest import make_tasks_due


@pytest.fixture
def calls():
    """Register a task that does what the test says, and records its calls."""
    record = {"runs": 0, "failures": [], "do": None}

    async def failed(reason, number):
        record["failures"].append(reason)

    @task("test", on_failure=failed)
    async def handler(number):
        record["runs"] += 1
        if record["do"]:
            await record["do"]()

    yield record
    del queue._handlers["test"]


async def add(count=1):
    async with SessionLocal() as db, db.begin():
        for number in range(count):
            enqueue(db, "test", number=number)


async def stored():
    async with SessionLocal() as db:
        return (await db.scalars(select(Task))).all()


async def test_a_task_exists_only_if_the_transaction_commits(calls):
    async with SessionLocal() as db:
        enqueue(db, "test", number=1)
        await db.flush()
        await db.rollback()
    assert await run_next() is False


async def test_each_task_runs_once_with_many_workers(calls):
    async def slowly():
        await asyncio.sleep(0.02)

    calls["do"] = slowly
    await add(8)
    assert all(await asyncio.gather(*(run_next() for _ in range(8))))
    assert (calls["runs"], await stored()) == (8, [])


async def test_errors_are_retried_later_and_then_given_up(calls):
    async def fail():
        raise RuntimeError("private text")

    calls["do"] = fail
    await add()
    await run_next()
    assert await run_next() is False  # not due yet
    for _ in range(4):
        await make_tasks_due()
        await run_next()
    [job] = await stored()
    assert (calls["runs"], calls["failures"]) == (5, [None])
    assert job.failed_at is not None
    assert job.error == "RuntimeError"  # not the message, which can be private
    await make_tasks_due()
    assert await run_next() is False


async def test_permanent_errors_are_not_retried(calls):
    async def fail():
        raise PermanentError("The file is empty.")

    calls["do"] = fail
    await add()
    await run_next()
    assert (calls["runs"], calls["failures"]) == (1, ["The file is empty."])


async def test_the_task_of_a_dead_worker_runs_again(calls):
    await add()
    assert await queue._claim()  # this worker dies here
    assert await run_next() is False  # its lease still holds
    async with SessionLocal() as db, db.begin():
        await db.execute(update(Task).values(run_at=Task.run_at - queue.LEASE - timedelta(1)))
    assert await run_next() is True
    assert (calls["runs"], await stored()) == (1, [])


async def test_a_task_that_kills_its_worker_does_not_run_forever(calls):
    await add()
    async with SessionLocal() as db, db.begin():
        await db.execute(update(Task).values(attempts=queue.MAX_ATTEMPTS))
    await run_next()
    assert (calls["runs"], len(calls["failures"])) == (0, 1)


async def test_a_worker_that_was_too_slow_changes_nothing(calls):
    async def lose_the_lease():
        async with SessionLocal() as db, db.begin():
            await db.execute(update(Task).values(attempts=Task.attempts + 1))

    calls["do"] = lose_the_lease
    await add()
    await run_next()
    assert len(await stored()) == 1  # it belongs to the other worker now


async def test_backlog(calls):
    assert await backlog() == (0, 0)
    await add(2)
    async with SessionLocal() as db, db.begin():
        await db.execute(update(Task).values(run_at=func.now() - text("interval '1 minute'")))
    count, seconds = await backlog()
    assert (count, round(seconds)) == (2, 60)
