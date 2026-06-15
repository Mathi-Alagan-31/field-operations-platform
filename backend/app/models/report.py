"""
Report = an async-generated aggregation job (the Celery story).

The row is created immediately (status=QUEUED) when the API accepts the request,
then a Celery worker updates it to PROCESSING -> COMPLETED/FAILED. The client
polls GET /reports/{id} to follow progress. This is the standard "async job"
API pattern: accept fast, work in the background, expose status.
"""
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text, func
from sqlalchemy import Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.enums import ReportStatus, ReportType


class Report(Base):
    __tablename__ = "reports"

    id: Mapped[int] = mapped_column(primary_key=True)
    type: Mapped[ReportType] = mapped_column(
        SAEnum(ReportType, native_enum=False, length=30), nullable=False
    )
    status: Mapped[ReportStatus] = mapped_column(
        SAEnum(ReportStatus, native_enum=False, length=20),
        default=ReportStatus.QUEUED,
        nullable=False,
    )
    # Where the finished artifact lives (S3 URL in prod, local path in dev). Null until done.
    result_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    # Populated on failure so the client/poller can see WHY it failed.
    error: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_by: Mapped[int] = mapped_column(ForeignKey("agents.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
