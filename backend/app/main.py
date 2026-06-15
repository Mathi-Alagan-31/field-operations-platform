"""
FastAPI application entrypoint.

Responsibilities kept here (and ONLY here):
  - construct the app
  - lifespan: warm/verify external connections on boot, clean up on shutdown
  - CORS (so the browser dashboard can call us)
  - mount routers

Everything else lives in api/ (routes), services/ (logic), core/ (plumbing).
"""
import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import (
    routes_auth,
    routes_location,
    routes_reports,
    routes_tasks,
    routes_ws,
)
from app.core.config import settings
from app.core.redis_client import redis_client
from app.services.ws_manager import redis_subscriber


@asynccontextmanager
async def lifespan(app: FastAPI):
    # ── startup ──
    # Fail fast: if Redis is unreachable we want to know at boot, not on the first
    # cache miss under load. (DB connectivity is proven by the first query / by
    # `alembic upgrade head` in the deploy step.)
    await redis_client.ping()
    # Start the ONE pub/sub -> WebSocket bridge for this process.
    subscriber_task = asyncio.create_task(redis_subscriber())
    yield
    # ── shutdown ──
    subscriber_task.cancel()
    await redis_client.aclose()


app = FastAPI(
    title=settings.APP_NAME,
    version="0.1.0",
    lifespan=lifespan,
)

# CORS: the React dashboard runs on a different origin (localhost:3000 in dev).
# In production, lock allow_origins down to your real dashboard domain.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"] if settings.DEBUG else ["https://your-dashboard.example"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health", tags=["health"])
async def health():
    """Liveness probe for the load balancer / your own curl smoke test."""
    return {"status": "ok", "env": settings.ENV}


# ── Routers ──  (more added as we build each feature)
app.include_router(routes_auth.router)
app.include_router(routes_tasks.router)
app.include_router(routes_location.router)
app.include_router(routes_reports.router)
app.include_router(routes_ws.router)
