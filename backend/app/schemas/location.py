"""Pydantic schemas for location pings."""
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class LocationPingIn(BaseModel):
    # GPS bounds enforced by validation — garbage coordinates never reach the DB.
    latitude: float = Field(..., ge=-90, le=90)
    longitude: float = Field(..., ge=-180, le=180)
    # When the PHONE captured the fix (may be old if it was queued offline).
    recorded_at: datetime
    # Device-generated UUID v4. The idempotency key that makes offline replay safe.
    client_id: str = Field(..., min_length=8, max_length=36)


class LocationBatchIn(BaseModel):
    """Body for draining the offline queue: many pings in one round-trip."""
    pings: list[LocationPingIn]


class LocationPingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    agent_id: int
    latitude: float
    longitude: float
    recorded_at: datetime
    synced_at: datetime
    client_id: str


class BatchResult(BaseModel):
    """Per-ping outcome so the client knows exactly what to drop from its queue."""
    accepted: list[str]    # client_ids newly stored
    duplicates: list[str]  # client_ids already present (also safe to drop)
