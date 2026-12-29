"""Each test process gets its own database and Redis database, so they can run in parallel."""

import asyncio
import os
import re
from pathlib import Path

WORKER = os.environ.get("PYTEST_XDIST_WORKER", "gw0")
# Parallel test processes inherit the variables changed below, so remember the original ones.
SERVER = os.environ.setdefault(
    "TEST_DATABASE_SERVER",
    os.environ.get("DATABASE_URL", "postgresql+asyncpg://app:app@localhost:5432/app"),
)
REDIS = os.environ.setdefault(
    "TEST_REDIS_SERVER", os.environ.get("REDIS_URL", "redis://localhost:6379/0")
)
DATABASE = f"test_{WORKER}"

os.environ.update(
    ENVIRONMENT="test",
    LLM_PROVIDER="demo",
    DATABASE_URL=re.sub(r"/[^/]*$", f"/{DATABASE}", SERVER),
    REDIS_URL=re.sub(r"/\d+$", f"/{int(WORKER[2:]) + 1}", REDIS),
)

import httpx  # noqa: E402
import pytest  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from sqlalchemy import text  # noqa: E402
from sqlalchemy.ext.asyncio import create_async_engine  # noqa: E402

import app.accounts.service as accounts  # noqa: E402
from app.db import Base, SessionLocal, engine  # noqa: E402
from app.main import create_app  # noqa: E402
from app.queue import Task, run_next  # noqa: E402
from app.ratelimit import redis  # noqa: E402
from tests.files import make_pdf  # noqa: E402

API = "/api/v1"


async def _recreate_database() -> None:
    server = create_async_engine(SERVER, isolation_level="AUTOCOMMIT")
    async with server.connect() as connection:
        await connection.execute(text(f"DROP DATABASE IF EXISTS {DATABASE} WITH (FORCE)"))
        await connection.execute(text(f"CREATE DATABASE {DATABASE}"))
    await server.dispose()


@pytest.fixture(scope="session", autouse=True)
def database():
    asyncio.run(_recreate_database())
    command.upgrade(Config(Path(__file__).parent.parent / "alembic.ini"), "head")


@pytest.fixture(autouse=True)
async def clean():
    tables = ", ".join(table.name for table in Base.metadata.sorted_tables)
    async with engine.begin() as connection:
        await connection.execute(text(f"TRUNCATE {tables}"))
    await redis.flushdb()


@pytest.fixture(scope="session")
async def application():
    yield create_app()
    await engine.dispose()
    await redis.aclose()


@pytest.fixture
def new_client(application):
    def make(**headers):
        transport = httpx.ASGITransport(application, raise_app_exceptions=False)
        return httpx.AsyncClient(transport=transport, base_url=f"http://test{API}", headers=headers)

    return make


@pytest.fixture
def client(new_client):
    return new_client()


@pytest.fixture
def inbox(monkeypatch):
    messages = []

    async def capture(to, subject, template, **values):
        messages.append({"to": to, **values})

    monkeypatch.setattr(accounts, "send_email", capture)
    return messages


async def run_tasks():
    """Run everything that is due, like a worker would."""
    while await run_next():
        pass


async def make_tasks_due():
    async with SessionLocal() as db, db.begin():
        await db.execute(text(f"UPDATE {Task.__tablename__} SET run_at = now()"))


@pytest.fixture
def sign_in(client, new_client, inbox):
    async def signed_in(email):
        assert (await client.post("/auth/code", json={"email": email})).status_code == 202
        await run_tasks()
        body = {"email": email, "code": inbox[-1]["code"]}
        response = await client.post("/auth/session", json=body)
        assert response.status_code == 201, response.text
        return new_client(Authorization=f"Bearer {response.json()['token']}")

    return signed_in


@pytest.fixture
def new_recruiter(sign_in):
    async def make(email="recruiter@example.com", company="Acme"):
        recruiter = await sign_in(email)
        assert (await recruiter.post("/company", json={"name": company})).status_code == 201
        return recruiter

    return make


@pytest.fixture
async def recruiter(new_recruiter):
    return await new_recruiter()


@pytest.fixture
async def candidate(sign_in):
    return await sign_in("candidate@example.com")


JOB = {
    "title": "Backend Engineer",
    "description": "Build APIs.",
    "skills": ["Python", "PostgreSQL"],
    "question_count": 2,
    "minutes": 30,
}


@pytest.fixture
async def job(recruiter):
    response = await recruiter.post("/jobs", json=JOB)
    assert response.status_code == 201, response.text
    return response.json()


async def upload(client, content=None, name="cv.pdf"):
    content = make_pdf() if content is None else content
    return await client.post("/cvs", files={"file": (name, content)})


async def prepared_interview(candidate, job):
    """Upload a CV, apply, and start the interview."""
    cv = (await upload(candidate)).json()
    await run_tasks()
    applied = await candidate.post(f"/jobs/{job['id']}/interviews", json={"cv_id": cv["id"]})
    assert applied.status_code == 202, applied.text
    await run_tasks()
    started = await candidate.post(f"/interviews/{applied.json()['id']}/start")
    assert started.status_code == 200, started.text
    return started.json()


async def answer_all(candidate, interview, text):
    while interview["question"]:
        body = {"question_id": interview["question"]["id"], "text": text}
        response = await candidate.post(f"/interviews/{interview['id']}/answers", json=body)
        assert response.status_code == 200, response.text
        interview = response.json()
    return interview
