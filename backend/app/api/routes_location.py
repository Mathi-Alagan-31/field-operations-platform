"""Location routes — protected. Single ping + batch (offline-queue drain)."""
from fastapi import APIRouter, Depends, HTTPException, status
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_agent
from app.core.redis_client import get_redis
from app.models.agent import Agent
from app.schemas.location import (
    BatchResult,
    LocationBatchIn,
    LocationPingIn,
    LocationPingOut,
)
from app.services import location_service

router = APIRouter(prefix="/location", tags=["location"])


@router.post("", response_model=LocationPingOut, status_code=status.HTTP_201_CREATED)
async def post_ping(
    data: LocationPingIn,
    current: Agent = Depends(get_current_agent),
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
):
    """Online path: one fresh ping. 409 if this client_id was already stored."""
    ping, created = await location_service.ingest_ping(db, redis, current.id, data)
    if not created:
        # The client treats 409 as success-equivalent and drops it from the queue.
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Duplicate ping (client_id already stored)",
        )
    return ping


@router.post("/batch", response_model=BatchResult)
async def post_batch(
    data: LocationBatchIn,
    current: Agent = Depends(get_current_agent),
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
):
    """
    Offline path: drain the device's queued pings in one round-trip on reconnect.
    Returns which client_ids were accepted vs already-present — both are safe for
    the client to delete locally.
    """
    accepted, duplicates = await location_service.ingest_batch(
        db, redis, current.id, data.pings
    )
    return BatchResult(accepted=accepted, duplicates=duplicates)
