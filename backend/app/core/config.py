"""
Centralised, typed application configuration.

WHY pydantic-settings instead of os.getenv() everywhere:
  - One place that documents every config knob the app has.
  - Type coercion + validation at startup: if ACCESS_TOKEN_EXPIRE_MINUTES is not
    an int, the app fails LOUDLY on boot instead of silently at request time.
  - `Settings` is a singleton (see bottom) so we parse the env exactly once.

Precedence (highest first): real environment variables > .env file > defaults below.
In Docker we inject real env vars; in local dev you copy .env.example -> .env.
"""
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,   # DATABASE_URL == database_url
        extra="ignore",         # don't crash on unrelated env vars
    )

    # ── App ───────────────────────────────────────────────────────────────────
    APP_NAME: str = "Field Ops Platform"
    ENV: str = "development"            # development | production
    DEBUG: bool = True

    # ── Database ──────────────────────────────────────────────────────────────
    # NOTE the "+asyncpg" — this selects the async driver. A plain
    # "postgresql://" URL would load psycopg2 (sync) and break our async engine.
    DATABASE_URL: str = "postgresql+asyncpg://fieldops:fieldops@localhost:5432/fieldops"

    # ── Redis ─────────────────────────────────────────────────────────────────
    REDIS_URL: str = "redis://localhost:6379/0"
    AGENT_STATE_TTL: int = 90          # seconds. 3x the 30s ping interval (see README)
    TASKS_CACHE_TTL: int = 60          # seconds. agent task list cache

    # ── Auth / JWT ────────────────────────────────────────────────────────────
    # In production this MUST come from the environment, never the default.
    JWT_SECRET: str = "dev-only-secret-change-me"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # ── Celery ────────────────────────────────────────────────────────────────
    # Reuse Redis as both broker and result backend to keep the stack small.
    # (At 10k agents we'd swap the broker for Kafka — see README scaling section.)
    CELERY_BROKER_URL: str = "redis://localhost:6379/1"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/2"

    # ── Reports / S3 ──────────────────────────────────────────────────────────
    REPORTS_BUCKET: str = ""           # empty => write report to local ./reports dir
    AWS_REGION: str = "ap-south-1"

    # ── Realtime ──────────────────────────────────────────────────────────────
    LOCATION_CHANNEL: str = "location_updates"   # Redis pub/sub channel name


@lru_cache
def get_settings() -> Settings:
    """Cached accessor so the .env is parsed once per process."""
    return Settings()


settings = get_settings()
