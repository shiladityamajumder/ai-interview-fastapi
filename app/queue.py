"""Background tasks, stored in PostgreSQL.

A task is added in the same transaction as the change that needs it, so neither exists
without the other. Workers claim tasks with SKIP LOCKED. Claiming moves `run_at` past the
longest time a task may take: if the worker dies, the task simply becomes due again.
"""

import asyncio
import random
from collections.abc import Awaitable, Callable
from datetime import datetime, timedelta
from typing import Any

import structlog
from sqlalchemy import Index, delete, func, select, text, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base, SessionLocal
from app.observability import TASKS

logger = structlog.get_logger(__name__)

TIMEOUT = timedelta(minutes=10)
LEASE = TIMEOUT + timedelta(minutes=1)
MAX_ATTEMPTS = 5
RETRY_SECONDS = (5, 30, 120, 600)


class Task(Base):
    __tablename__ = "tasks"

    kind: Mapped[str]
    payload: Mapped[dict[str, Any]]
    attempts: Mapped[int] = mapped_column(default=0)
    run_at: Mapped[datetime] = mapped_column(server_default=func.now())
    failed_at: Mapped[datetime | None]
    error: Mapped[str | None]

    __table_args__ = (Index("ix_tasks_due", "run_at", postgresql_where=text("failed_at IS NULL")),)


class PermanentError(Exception):
    """Trying again cannot help. The message is shown to the user."""


type Handler = Callable[..., Awaitable[None]]
_handlers: dict[str, tuple[Handler, Handler | None]] = {}


def task(kind: str, *, on_failure: Handler | None = None) -> Callable[[Handler], Handler]:
    """Register a handler. It can run more than once, so it must check what is already done."""

    def register(handler: Handler) -> Handler:
        _handlers[kind] = (handler, on_failure)
        return handler

    return register


def enqueue(db: AsyncSession, kind: str, **payload: Any) -> None:
    """Add a task to the current transaction."""
    db.add(Task(kind=kind, payload=payload))


async def _claim() -> Task | None:
    due = (
        select(Task.id)
        .where(Task.failed_at.is_(None), Task.run_at <= func.now())
        .order_by(Task.run_at)
        .limit(1)
        .with_for_update(skip_locked=True)
        .scalar_subquery()
    )
    async with SessionLocal() as db, db.begin():
        claimed = await db.scalars(
            update(Task)
            .where(Task.id == due)
            .values(attempts=Task.attempts + 1, run_at=func.now() + LEASE)
            .returning(Task)
        )
        return claimed.one_or_none()


async def run_next() -> bool:
    """Run one task that is due. Return False if there is none."""
    job = await _claim()
    if job is None:
        return False
    handler, on_failure = _handlers[job.kind]
    log = logger.bind(task=job.kind, task_id=str(job.id), attempt=job.attempts)
    error: Exception | None = None
    if job.attempts > MAX_ATTEMPTS:  # the worker died every time
        error = PermanentError("The task never finished.")
    else:
        try:
            async with asyncio.timeout(TIMEOUT.total_seconds()):
                await handler(**job.payload)
        except Exception as exc:
            error = exc

    # Ignore the outcome if the lease ran out and another worker has claimed the task since.
    mine = (Task.id == job.id, Task.attempts == job.attempts)
    if error is None:
        async with SessionLocal() as db, db.begin():
            await db.execute(delete(Task).where(*mine))
        TASKS.labels(job.kind, "done").inc()
        log.info("task_done")
        return True

    final = isinstance(error, PermanentError) or job.attempts >= MAX_ATTEMPTS
    # Unexpected errors can quote private data, so store and log only their type.
    reason = str(error) if isinstance(error, PermanentError) else type(error).__name__
    TASKS.labels(job.kind, "failed" if final else "retried").inc()
    log.warning("task_failed", final=final, reason=reason, exc_info=error)
    if final and on_failure:
        await on_failure(reason if isinstance(error, PermanentError) else None, **job.payload)
    wait = RETRY_SECONDS[min(job.attempts, len(RETRY_SECONDS)) - 1] * random.uniform(0.8, 1.2)  # noqa: S311
    async with SessionLocal() as db, db.begin():
        await db.execute(
            update(Task)
            .where(*mine)
            .values(
                error=reason,
                failed_at=func.now() if final else None,
                run_at=func.now() + timedelta(seconds=wait),
            )
        )
    return True


async def backlog() -> tuple[int, float]:
    """How many tasks are due, and how many seconds the oldest has waited."""
    async with SessionLocal() as db:
        count, oldest = (
            await db.execute(
                select(
                    func.count(), func.extract("epoch", func.now() - func.min(Task.run_at))
                ).where(Task.failed_at.is_(None), Task.run_at <= func.now())
            )
        ).one()
    return count, float(oldest or 0)
