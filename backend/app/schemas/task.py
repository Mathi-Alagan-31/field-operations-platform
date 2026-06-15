"""Pydantic schemas for tasks."""
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models.enums import TaskStatus


class TaskCreate(BaseModel):
    title: str
    description: str | None = None
    assigned_agent_id: int


class TaskStatusUpdate(BaseModel):
    status: TaskStatus     # Pydantic validates it's one of the enum values


class TaskOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    description: str | None
    assigned_agent_id: int
    status: TaskStatus
    created_at: datetime
    updated_at: datetime
