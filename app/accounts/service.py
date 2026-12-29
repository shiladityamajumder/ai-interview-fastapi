"""Signing in with a code sent by email. There are no passwords to steal or forget."""

import hashlib
import hmac
import secrets
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.accounts.models import Company, LoginCode, Session, User
from app.config import get_settings
from app.db import SessionLocal
from app.email import send_email
from app.errors import Problem
from app.queue import enqueue, task

MAX_GUESSES = 5


def _hash_code(email: str, code: str) -> str:
    # A plain hash of six digits could be reversed in a moment. This one needs our key too.
    key = get_settings().secret_key.get_secret_value().encode()
    return hmac.new(key, f"{email}:{code}".encode(), hashlib.sha256).hexdigest()


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


async def request_code(db: AsyncSession, email: str) -> None:
    enqueue(db, "send_code", email=email)
    await db.commit()


@task("send_code")
async def send_code(email: str) -> None:
    """Create the code here rather than in the request, so that it is never stored readably."""
    code = f"{secrets.randbelow(1_000_000):06}"
    minutes = get_settings().code_minutes
    fresh = {
        "code_hash": _hash_code(email, code),
        "attempts": 0,
        "expires_at": datetime.now(UTC) + timedelta(minutes=minutes),
    }
    async with SessionLocal() as db, db.begin():
        statement = insert(LoginCode).values(email=email, **fresh)
        await db.execute(statement.on_conflict_do_update(index_elements=["email"], set_=fresh))
    await send_email(email, f"Your sign-in code is {code}", "code", code=code, minutes=minutes)


async def sign_in(db: AsyncSession, email: str, code: str) -> tuple[str, User]:
    """Exchange a code for a session token. The first sign-in creates the account."""
    invalid = Problem(400, "invalid_code", "This code is wrong or has expired.")
    # The lock makes simultaneous guesses wait for each other, so all of them are counted.
    row = await db.scalar(select(LoginCode).where(LoginCode.email == email).with_for_update())
    if row is None or row.attempts >= MAX_GUESSES or row.expires_at < datetime.now(UTC):
        raise invalid
    if not hmac.compare_digest(row.code_hash, _hash_code(email, code)):
        row.attempts += 1
        await db.commit()
        raise invalid
    await db.delete(row)
    user = await db.scalar(select(User).where(User.email == email))
    if user is None:
        user = User(email=email)
        db.add(user)
        await db.flush()
    token = secrets.token_urlsafe(32)
    expires_at = datetime.now(UTC) + timedelta(days=get_settings().session_days)
    db.add(Session(user_id=user.id, token_hash=_hash_token(token), expires_at=expires_at))
    await db.commit()
    return token, user


async def find_user(db: AsyncSession, token: str) -> User | None:
    session = await db.scalar(
        select(Session).where(
            Session.token_hash == _hash_token(token), Session.expires_at > func.now()
        )
    )
    return session.user if session else None


async def sign_out(db: AsyncSession, token: str) -> None:
    await db.execute(delete(Session).where(Session.token_hash == _hash_token(token)))
    await db.commit()


async def create_company(db: AsyncSession, user: User, name: str) -> User:
    if user.company_id:
        raise Problem(409, "has_company", "You already belong to a company.")
    user.company = Company(name=name)
    await db.commit()
    return user


async def delete_account(db: AsyncSession, user: User) -> None:
    """Delete the person and everything about them: CVs, interviews, answers and sessions."""
    if user.company:  # it has no other members, and takes its jobs along
        await db.delete(user.company)
    await db.execute(delete(LoginCode).where(LoginCode.email == user.email))
    await db.execute(delete(User).where(User.id == user.id))
    await db.commit()


async def delete_expired() -> None:
    async with SessionLocal() as db, db.begin():
        await db.execute(delete(LoginCode).where(LoginCode.expires_at < func.now()))
        await db.execute(delete(Session).where(Session.expires_at < func.now()))
