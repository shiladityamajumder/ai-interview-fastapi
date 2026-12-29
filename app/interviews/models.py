import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import CheckConstraint, ForeignKey, Index, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.accounts.models import User
from app.cvs.models import CV
from app.db import Base
from app.interviews.ai import talks_to_model
from app.jobs.models import Job


class Interview(Base):
    """One candidate's interview for one job.

    preparing -> ready -> in_progress -> evaluating -> completed
    `failed` means that the model did not manage to prepare or evaluate it.
    """

    __tablename__ = "interviews"

    job_id: Mapped[uuid.UUID] = mapped_column(ForeignKey(Job.id, ondelete="CASCADE"))
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey(User.id, ondelete="CASCADE"), index=True)
    cv_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey(CV.id, ondelete="SET NULL"), index=True
    )
    status: Mapped[str] = mapped_column(default="preparing")
    deadline: Mapped[datetime | None]
    score: Mapped[int | None]
    decision: Mapped[str | None]
    decided_at: Mapped[datetime | None]

    job: Mapped[Job] = relationship(lazy="joined")
    user: Mapped[User] = relationship(lazy="joined")
    cv: Mapped[CV | None] = relationship(lazy="joined")
    questions: Mapped[list[Question]] = relationship(
        lazy="selectin", order_by="Question.position", passive_deletes=True
    )

    __table_args__ = (
        UniqueConstraint("job_id", "user_id"),
        CheckConstraint(
            "status IN ('preparing', 'ready', 'in_progress', 'evaluating', 'completed', 'failed')",
            name="status",
        ),
        CheckConstraint("score BETWEEN 0 AND 100", name="score"),
        CheckConstraint("decision IN ('advance', 'reject')", name="decision"),
        Index("ix_interviews_overdue", "deadline", postgresql_where=text("status = 'in_progress'")),
    )

    @property
    def talks_to_model(self) -> bool:
        return any(question.talks_to_model for question in self.questions)


class Question(Base):
    __tablename__ = "questions"

    interview_id: Mapped[uuid.UUID] = mapped_column(ForeignKey(Interview.id, ondelete="CASCADE"))
    position: Mapped[int]
    text: Mapped[str]
    skill: Mapped[str]
    points: Mapped[list[str]]  # what a good answer contains; candidates never see it
    answer: Mapped[str | None]
    findings: Mapped[list[dict[str, Any]] | None]
    feedback: Mapped[str | None]
    score: Mapped[int | None]

    __table_args__ = (UniqueConstraint("interview_id", "position"),)

    @property
    def talks_to_model(self) -> bool:
        return talks_to_model(self.answer)
