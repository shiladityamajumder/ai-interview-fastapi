import uuid

from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.accounts.models import Company
from app.db import Base


class Job(Base):
    __tablename__ = "jobs"

    company_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey(Company.id, ondelete="CASCADE"), index=True
    )
    title: Mapped[str]
    description: Mapped[str]
    skills: Mapped[list[str]]  # what the interview asks about
    question_count: Mapped[int]
    minutes: Mapped[int]
    is_open: Mapped[bool] = mapped_column(default=True)
    company: Mapped[Company] = relationship(lazy="joined")
