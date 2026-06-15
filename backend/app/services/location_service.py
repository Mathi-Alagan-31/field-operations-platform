"""
Location ingestion: the hot path. Three jobs per accepted ping:
  1. Durable write to Postgres (location_pings).
  2. Update the agent's CURRENT-STATE cache in Redis (TTL 90s).
  3. Publish to the Redis pub/sub channel so live dashboards update instantly.

IDEMPOTENCY (the offline-sync server side):
  Each ping carries a client-generated client_id with a UNIQUE constraint. If the
  phone replays a ping we already stored (common after a flaky reconnect), the
  INSERT raises IntegrityError. We catch it and report "duplicate" rather than
  erroring — so a replay is a no-op, never a double-write. The client treats both
  "accepted" and "duplicate" as success and drops the ping from its local queue.

WHY cache current state but NOT history:
  The dashboard only needs each agent's LATEST position + freshness. That's one
  small, hot value per agent => perfect for Redis with a TTL. History is
  append-only and only read by batch reports => lives in Postgres only.
  TTL = 90s = 3x the 30s ping interval: after 3 missed pings the agent is
  considered stale and naturally falls out of the cache.
"""
import json

from redis.asyncio import Redis
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.location import LocationPing
from app.schemas.location import LocationPingIn


def _state_key(agent_id: int) -> str:
    return f"agent:{agent_id}:state"


async def _publish_state(redis: Redis, agent_id: int, ping: LocationPing) -> None:
    """Write current-state cache + fan out to dashboards via pub/sub."""
    state = {
        "agent_id": agent_id,
        "latitude": ping.latitude,
        "longitude": ping.longitude,
        "recorded_at": ping.recorded_at.isoformat(),
    }
    # Cache stores the PURE state (read on dashboard connect to build a snapshot).
    await redis.set(_state_key(agent_id), json.dumps(state), ex=settings.AGENT_STATE_TTL)
    # The realtime message is TAGGED so the browser can tell a live update apart
    # from the initial snapshot it receives on connect.
    await redis.publish(
        settings.LOCATION_CHANNEL, json.dumps({"type": "agent_update", **state})
    )


async def ingest_ping(
    db: AsyncSession, redis: Redis, agent_id: int, data: LocationPingIn
) -> tuple[LocationPing | None, bool]:
    """
    Returns (ping, created). created=False means it was a duplicate client_id
    (already stored) — caller turns that into HTTP 409.
    """
    ping = LocationPing(
        agent_id=agent_id,
        latitude=data.latitude,
        longitude=data.longitude,
        recorded_at=data.recorded_at,
        client_id=data.client_id,
    )
    db.add(ping)
    try:
        await db.commit()
    except IntegrityError:
        # UNIQUE(client_id) violated -> this exact ping is already stored.
        await db.rollback()
        return None, False

    await db.refresh(ping)
    await _publish_state(redis, agent_id, ping)
    return ping, True


async def ingest_batch(
    db: AsyncSession, redis: Redis, agent_id: int, items: list[LocationPingIn]
) -> tuple[list[str], list[str]]:
    """
    Drain an offline queue. We process pings INDIVIDUALLY (each its own
    transaction) so one duplicate doesn't roll back the whole batch.

    Tradeoff noted for the interview: per-ping commits are simpler and isolate
    failures, but chattier. At high volume you'd switch to
    `INSERT ... ON CONFLICT (client_id) DO NOTHING RETURNING client_id` to do the
    whole batch in one statement and let Postgres dedupe.
    """
    accepted: list[str] = []
    duplicates: list[str] = []
    for item in items:
        _, created = await ingest_ping(db, redis, agent_id, item)
        (accepted if created else duplicates).append(item.client_id)
    return accepted, duplicates
