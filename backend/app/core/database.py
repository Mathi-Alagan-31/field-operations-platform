"""
Async SQLAlchemy 2.0 engine + session management.

KEY IDEAS for the interview:
  - One engine per process. The engine owns a connection POOL; creating engines
    per-request would exhaust Postgres connections instantly.
  - One session per request. Sessions are NOT thread/async-safe to share; we mint
    a fresh one per request via the get_db() dependency and close it after.
  - expire_on_commit=False: after commit, SQLAlchemy would normally expire all
    loaded attributes (forcing a re-SELECT on next access). In an async app that
    re-SELECT would be an *implicit await* on an already-closed session -> error.
    Disabling it lets us safely return ORM objects after commit.
"""
from typing import AsyncGenerator

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

from app.core.config import settings

# echo=settings.DEBUG logs every SQL statement in dev (great for learning what the
# ORM actually emits), silent in production.
engine = create_async_engine(
    settings.DATABASE_URL,
    echo=settings.DEBUG,
    pool_pre_ping=True,   # detect+replace dead connections (e.g. after DB restart)
    pool_size=10,         # baseline pooled connections
    max_overflow=20,      # burst capacity above pool_size under load
)

AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


class Base(DeclarativeBase):
    """Declarative base every ORM model inherits from."""
    pass


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """
    FastAPI dependency that yields a request-scoped session.

    We do NOT auto-commit here. Services decide their own transaction
    boundaries (commit on success, rollback on error) — auto-committing on
    yield-return hides partial-write bugs. We only guarantee cleanup.
    """
    async with AsyncSessionLocal() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise
        # session is closed automatically by the `async with` block.
