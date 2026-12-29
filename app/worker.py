"""Runs background tasks: `python -m app.worker`."""

import asyncio
import contextlib
import signal
import sys

import structlog
from prometheus_client import start_http_server

import app.interviews.service  # noqa: F401 - registers the tasks of all parts
from app.accounts.service import delete_expired
from app.config import get_settings
from app.db import engine
from app.interviews.service import submit_overdue
from app.observability import configure_logging
from app.queue import run_next

logger = structlog.get_logger(__name__)

METRICS_PORT = 9000


async def _pause(stop: asyncio.Event, seconds: float) -> None:
    with contextlib.suppress(TimeoutError):
        async with asyncio.timeout(seconds):
            await stop.wait()


async def _work(stop: asyncio.Event) -> None:
    while not stop.is_set():
        try:
            if not await run_next():
                await _pause(stop, 1)
        except Exception:  # the database is away, for example
            logger.exception("worker_error")
            await _pause(stop, 5)


async def _housekeeping(stop: asyncio.Event) -> None:
    while not stop.is_set():
        try:
            await submit_overdue()
            await delete_expired()
        except Exception:
            logger.exception("housekeeping_error")
        await _pause(stop, 15)


async def main() -> None:
    settings = get_settings()
    configure_logging(settings.log_level, json=settings.is_production)
    stop = asyncio.Event()
    if sys.platform != "win32":
        for number in (signal.SIGTERM, signal.SIGINT):
            asyncio.get_running_loop().add_signal_handler(number, stop.set)
    start_http_server(METRICS_PORT)
    logger.info("worker_started", concurrency=settings.worker_concurrency)
    async with asyncio.TaskGroup() as group:
        group.create_task(_housekeeping(stop))
        for _ in range(settings.worker_concurrency):
            group.create_task(_work(stop))
    await engine.dispose()
    logger.info("worker_stopped")


if __name__ == "__main__":
    asyncio.run(main())
