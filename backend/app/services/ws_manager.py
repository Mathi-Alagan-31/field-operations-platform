"""
WebSocket fan-out + the Redis pub/sub bridge.

Two pieces:
  1. ConnectionManager — tracks every connected dashboard socket and broadcasts
     a message to all of them. In-memory, per-process.
  2. redis_subscriber — ONE long-lived task per process that listens on the
     Redis `location_updates` channel and pushes each message to the manager.

WHY this shape:
  POST /location publishes to Redis; it has no idea who's watching. The subscriber
  is the only thing coupling Redis -> WebSockets. This decoupling is what makes the
  system horizontally scalable: run N API processes, each with its own subscriber +
  socket set, all fed by the same Redis channel. (At 10k agents this is the seam
  where Redis pub/sub becomes the bottleneck and you'd move to Kafka — see README.)

SCALING CAVEAT to say out loud: in-memory connection state means a dashboard is
pinned to one process. Fine behind a single node or with sticky sessions; a
dedicated WS gateway is the next step.
"""
import asyncio
import json

from fastapi import WebSocket

from app.core.config import settings
from app.core.redis_client import redis_client


class ConnectionManager:
    def __init__(self) -> None:
        self.active: set[WebSocket] = set()

    async def connect(self, ws: WebSocket) -> None:
        await ws.accept()
        self.active.add(ws)

    def disconnect(self, ws: WebSocket) -> None:
        self.active.discard(ws)   # discard, not remove: no KeyError on double-disconnect

    async def broadcast(self, message: str) -> None:
        # Iterate a COPY: sockets may be removed mid-broadcast if a send fails.
        dead: list[WebSocket] = []
        for ws in list(self.active):
            try:
                await ws.send_text(message)
            except Exception:
                dead.append(ws)     # client vanished without a clean close
        for ws in dead:
            self.disconnect(ws)


manager = ConnectionManager()


async def redis_subscriber() -> None:
    """
    Long-running task (started in lifespan). Bridges Redis pub/sub -> WebSockets.
    Cancelled on shutdown.
    """
    pubsub = redis_client.pubsub()
    await pubsub.subscribe(settings.LOCATION_CHANNEL)
    try:
        async for message in pubsub.listen():
            if message["type"] == "message":
                # message["data"] is already a JSON string ({"type":"agent_update",...})
                await manager.broadcast(message["data"])
    except asyncio.CancelledError:
        pass
    finally:
        await pubsub.unsubscribe(settings.LOCATION_CHANNEL)
        await pubsub.aclose()


async def current_snapshot() -> str:
    """
    Build the initial payload a dashboard gets on connect: every agent's last known
    state that's still in the cache (i.e. pinged within the TTL window).
    SCAN (not KEYS) so we don't block Redis on large keyspaces.
    """
    agents = []
    async for key in redis_client.scan_iter(match="agent:*:state"):
        raw = await redis_client.get(key)
        if raw:
            agents.append(json.loads(raw))
    return json.dumps({"type": "snapshot", "agents": agents})
