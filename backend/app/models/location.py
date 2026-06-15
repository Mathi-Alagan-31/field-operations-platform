"""
LocationPing = one GPS fix from an agent's phone.

This is the highest-volume table (every agent writes one row every 30s) and the
star of two interview stories:

  1. THE INDEX STORY:
     The dashboard/report query is always "pings for agent X, newest first".
     A composite index on (agent_id, recorded_at DESC) turns that from a Seq Scan
     into an Index Scan. We declare it explicitly below as idx_location_agent_time.

  2. THE OFFLINE-SYNC / IDEMPOTENCY STORY:
     When the phone is offline it queues pings locally and replays them on
     reconnect. A flaky connection can make it replay a ping the server ALREADY
     stored. To make replays safe we give every ping a client-generated UUID
     (`client_id`) with a UNIQUE constraint. A duplicate insert hits that
     constraint and the API returns 409 — the client treats 409 as "already
     accepted" and drops it from the queue. This is idempotency done right:
     dedup on a stable client key, NOT on a fragile (agent, timestamp) pair.
"""
from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, Index, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class LocationPing(Base):
    __tablename__ = "location_pings"

    id: Mapped[int] = mapped_column(primary_key=True)
    agent_id: Mapped[int] = mapped_column(ForeignKey("agents.id"), nullable=False)

    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)

    # recorded_at = when the PHONE captured the fix (may be minutes old if it was
    # queued offline). This is what we ORDER BY and report on.
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    # synced_at = when the SERVER received it. recorded_at != synced_at is exactly
    # the signal that a ping was delivered late from the offline queue.
    synced_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    # Idempotency key generated on the device (UUID v4 as string). UNIQUE => safe replays.
    client_id: Mapped[str] = mapped_column(String(36), unique=True, nullable=False)

    agent: Mapped["Agent"] = relationship(back_populates="pings")  # noqa: F821

    __table_args__ = (
        # The index we "added after profiling" — supports WHERE agent_id = ?
        # ORDER BY recorded_at DESC. The DESC in the index matches the query's
        # sort so Postgres can read it forward without an extra sort step.
        Index("idx_location_agent_time", "agent_id", recorded_at.desc()),
    )
