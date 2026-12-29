import uuid
from typing import Any

from sqlalchemy import CheckConstraint, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from app.accounts.models import User
from app.db import Base


class CV(Base):
    """An uploaded CV. The file is in the database, so deleting the row deletes all of it."""

    __tablename__ = "cvs"

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey(User.id, ondelete="CASCADE"), index=True)
    filename: Mapped[str]
    content: Mapped[bytes] = mapped_column(deferred=True)  # loaded only when asked for
    status: Mapped[str] = mapped_column(default="reading")
    problem: Mapped[str | None]
    profile: Mapped[dict[str, Any] | None]

    __table_args__ = (
        CheckConstraint("status IN ('reading', 'ready', 'failed')", name="status"),
        CheckConstraint("(status = 'ready') = (profile IS NOT NULL)", name="ready_has_profile"),
    )
