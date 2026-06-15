"""
Agent = a field operative (the mobile app user).

SQLAlchemy 2.0 style: `Mapped[...]` type annotations + `mapped_column(...)`.
This gives full static typing — your IDE knows agent.email is a str.
"""
from datetime import datetime

from sqlalchemy import Boolean, DateTime, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class Agent(Base):
    __tablename__ = "agents"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    # unique + indexed: we look agents up by email at login on every auth.
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # server_default=func.now() => Postgres sets the timestamp, not Python. Keeps
    # created_at correct even for rows inserted by raw SQL / migrations / seeds.
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    # ORM relationships (no extra DB columns; just convenient navigation).
    tasks: Mapped[list["Task"]] = relationship(back_populates="agent")  # noqa: F821
    pings: Mapped[list["LocationPing"]] = relationship(back_populates="agent")  # noqa: F821
