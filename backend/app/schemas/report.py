"""Pydantic schemas for reports."""
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models.enums import ReportStatus, ReportType


class ReportCreate(BaseModel):
    type: ReportType = ReportType.DAILY_ACTIVITY


class ReportOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    type: ReportType
    status: ReportStatus
    result_url: str | None
    error: str | None
    created_at: datetime
    completed_at: datetime | None
