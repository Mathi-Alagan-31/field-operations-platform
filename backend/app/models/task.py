"""Task = a job assigned to a field agent (e.g. 'Install router at site 42')."""
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text, func
from sqlalchemy import Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.enums import TaskStatus


class Task(Base):
    __tablename__ = "tasks"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    # index=True: the hot query is "tasks for THIS agent", filtered by agent_id.
    # ondelete handling left at DB default; in practice agents are deactivated, not deleted.
    assigned_agent_id: Mapped[int] = mapped_column(
        ForeignKey("agents.id"), index=True, nullable=False
    )

    # native_enum=False => store as VARCHAR with a CHECK constraint instead of a real
    # Postgres ENUM type. Easier to evolve (adding a status doesn't need ALTER TYPE).
    status: Mapped[TaskStatus] = mapped_column(
        SAEnum(TaskStatus, native_enum=False, length=20),
        default=TaskStatus.PENDING,
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),   # auto-bumped whenever the row is UPDATEd
        nullable=False,
    )

    agent: Mapped["Agent"] = relationship(back_populates="tasks")  # noqa: F821
