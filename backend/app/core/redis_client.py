"""
Shared async Redis client.

We keep ONE client per process. redis-py's async client is backed by a connection
pool internally, so a single module-level client is the correct pattern — do not
create a new Redis() per request.

Used for three distinct jobs in this app (all on the same server, different logical DBs):
  1. Cache  — agent current state + task lists (redis://.../0)
  2. Broker — Celery task queue           (redis://.../1)  [configured in celery_app]
  3. Pub/Sub — location_updates fan-out to WebSocket dashboards
"""
import redis.asyncio as redis

from app.core.config import settings

# decode_responses=True => we get str back instead of bytes. Simpler for JSON work;
# the tiny decode cost is irrelevant at our scale.
redis_client: redis.Redis = redis.from_url(
    settings.REDIS_URL,
    decode_responses=True,
)


async def get_redis() -> redis.Redis:
    """FastAPI dependency for injecting the shared Redis client into routes/services."""
    return redis_client
