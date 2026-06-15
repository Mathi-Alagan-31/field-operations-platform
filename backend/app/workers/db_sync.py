"""
Synchronous SQLAlchemy session — used ONLY by Celery tasks.

The API uses an async engine (asyncpg). Celery tasks are sync, so they get their
own sync engine (psycopg2). We derive the sync URL from the same DATABASE_URL by
swapping the driver, so there's still ONE connection string to configure.
"""
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import settings

# postgresql+asyncpg://...  ->  postgresql+psycopg2://...
SYNC_DATABASE_URL = settings.DATABASE_URL.replace("+asyncpg", "+psycopg2")

sync_engine = create_engine(SYNC_DATABASE_URL, pool_pre_ping=True)
SyncSessionLocal = sessionmaker(bind=sync_engine, expire_on_commit=False)
