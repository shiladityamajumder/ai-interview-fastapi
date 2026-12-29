import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


class Company(Base):
    __tablename__ = "companies"

    name: Mapped[str]


class User(Base):
    """A person. Someone who belongs to a company is a recruiter, everyone else a candidate."""

    __tablename__ = "users"

    email: Mapped[str] = mapped_column(unique=True)
    full_name: Mapped[str] = mapped_column(default="")
    company_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey(Company.id, ondelete="CASCADE"), index=True
    )
    company: Mapped[Company | None] = relationship(lazy="joined")

    __table_args__ = (CheckConstraint("email = lower(email)", name="email_is_lowercase"),)


class LoginCode(Base):
    """The newest code sent to an address."""

    __tablename__ = "login_codes"

    email: Mapped[str] = mapped_column(unique=True)
    code_hash: Mapped[str]
    attempts: Mapped[int] = mapped_column(default=0)
    expires_at: Mapped[datetime]


class Session(Base):
    __tablename__ = "sessions"

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey(User.id, ondelete="CASCADE"), index=True)
    token_hash: Mapped[str] = mapped_column(unique=True)
    expires_at: Mapped[datetime]
    user: Mapped[User] = relationship(lazy="joined")
