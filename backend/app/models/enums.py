"""Enums shared by ORM models and Pydantic schemas (single source of truth)."""
import enum


class TaskStatus(str, enum.Enum):
    # str-mixin so these serialize to plain strings in JSON and store as text in PG.
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class ReportStatus(str, enum.Enum):
    QUEUED = "queued"          # row created, Celery task dispatched
    PROCESSING = "processing"  # worker picked it up
    COMPLETED = "completed"    # result_url populated
    FAILED = "failed"


class ReportType(str, enum.Enum):
    DAILY_ACTIVITY = "daily_activity"   # per-agent ping counts / distance for a day
    COVERAGE = "coverage"               # area coverage summary
