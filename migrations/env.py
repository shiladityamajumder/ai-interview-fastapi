"""Tells Alembic how to reach the database and what the tables should look like."""

import asyncio

from alembic import context
from sqlalchemy import Connection, text
from sqlalchemy.ext.asyncio import create_async_engine

import app.interviews.models
import app.queue  # noqa: F401 - these two imports load every table
from app.config import get_settings
from app.db import Base


def _run(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        # Two deployments at once would otherwise run the same migration twice.
        connection.execute(text("SELECT pg_advisory_xact_lock(727274)"))
        context.run_migrations()


async def _main() -> None:
    engine = create_async_engine(get_settings().database_url)
    async with engine.connect() as connection:
        await connection.run_sync(_run)
    await engine.dispose()


asyncio.run(_main())
