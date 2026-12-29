import asyncio
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select, update

from app.accounts.models import LoginCode, Session, User
from app.cvs.models import CV
from app.db import SessionLocal
from app.interviews.models import Interview, Question
from app.jobs.models import Job
from tests.conftest import prepared_interview, run_tasks

EMAIL = "new@example.com"


async def send_code(client, inbox, email=EMAIL):
    await client.post("/auth/code", json={"email": email})
    await run_tasks()
    return inbox[-1]["code"]


async def try_code(client, code, email=EMAIL):
    return await client.post("/auth/session", json={"email": email, "code": code})


def wrong(code):
    return f"{(int(code) + 1) % 1_000_000:06}"


async def test_signing_in_creates_the_account_once(sign_in):
    first = await (await sign_in(EMAIL)).get("/me")
    second = await (await sign_in("NEW@Example.com")).get("/me")
    assert first.json() == second.json()
    assert first.json()["email"] == EMAIL


async def test_a_code_works_once(client, inbox):
    code = await send_code(client, inbox)
    assert (await try_code(client, code)).status_code == 201
    assert (await try_code(client, code)).status_code == 400


async def test_a_new_code_replaces_the_old_one(client, inbox):
    old, new = await send_code(client, inbox), await send_code(client, inbox)
    if old != new:
        assert (await try_code(client, old)).status_code == 400
    assert (await try_code(client, new)).status_code == 201


async def test_codes_expire(client, inbox):
    code = await send_code(client, inbox)
    async with SessionLocal() as db, db.begin():
        await db.execute(update(LoginCode).values(expires_at=datetime.now(UTC)))
    assert (await try_code(client, code)).json()["code"] == "invalid_code"


async def test_five_wrong_guesses_end_a_code_even_in_parallel(client, inbox):
    code = await send_code(client, inbox)
    await asyncio.gather(*(try_code(client, wrong(code)) for _ in range(5)))
    assert (await try_code(client, code)).status_code == 400


async def test_the_database_holds_no_usable_secrets(client, inbox):
    code = await send_code(client, inbox)
    async with SessionLocal() as db:
        assert code not in (await db.scalar(select(LoginCode.code_hash)))
    token = (await try_code(client, code)).json()["token"]
    async with SessionLocal() as db:
        assert token not in (await db.scalar(select(Session.token_hash)))


async def test_only_so_many_codes_per_address(client):
    statuses = [
        (await client.post("/auth/code", json={"email": EMAIL})).status_code for _ in range(6)
    ]
    assert statuses == [202] * 5 + [429]


async def test_signing_out_takes_effect_at_once(sign_in):
    client = await sign_in(EMAIL)
    assert (await client.delete("/auth/session")).status_code == 204
    response = await client.get("/me")
    assert (response.status_code, response.json()["code"]) == (401, "session_ended")


async def test_sessions_expire(sign_in):
    client = await sign_in(EMAIL)
    async with SessionLocal() as db, db.begin():
        await db.execute(update(Session).values(expires_at=datetime.now(UTC) - timedelta(1)))
    assert (await client.get("/me")).status_code == 401


async def test_private_endpoints_need_a_session(client):
    for path in ("/me", "/cvs", "/interviews", "/company/jobs"):
        response = await client.get(path)
        assert (response.status_code, response.json()["code"]) == (401, "not_signed_in")


async def test_profile(sign_in):
    client = await sign_in(EMAIL)
    changed = await client.patch("/me", json={"full_name": " Asha Rao "})
    assert changed.json()["full_name"] == "Asha Rao"
    assert (await client.patch("/me", json={"email": "x@example.com"})).status_code == 422


async def test_a_company_makes_you_a_recruiter(sign_in):
    client = await sign_in(EMAIL)
    assert (await client.get("/company/jobs")).status_code == 403
    assert (await client.post("/company", json={"name": "Acme"})).json()["company"][
        "name"
    ] == "Acme"
    assert (await client.get("/company/jobs")).status_code == 200
    assert (await client.post("/company", json={"name": "Again"})).status_code == 409


async def test_deleting_an_account_deletes_everything_about_it(recruiter, candidate, job):
    await prepared_interview(candidate, job)
    assert (await candidate.delete("/me")).status_code == 204
    assert (await candidate.get("/me")).status_code == 401
    async with SessionLocal() as db:
        for table in (CV, Interview, Question):
            assert await db.scalar(select(func.count()).select_from(table)) == 0
    assert (await recruiter.delete("/me")).status_code == 204
    async with SessionLocal() as db:
        for table in (User, Job, Session):
            assert await db.scalar(select(func.count()).select_from(table)) == 0
