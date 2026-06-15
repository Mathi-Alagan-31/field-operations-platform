"""
Import every model here so that:
  - `from app.models import *` works, and
  - Alembic's autogenerate sees ALL tables via Base.metadata. If a model isn't
    imported before alembic runs, it won't appear in the migration.
"""
from app.models.agent import Agent
from app.models.task import Task
from app.models.location import LocationPing
from app.models.report import Report

__all__ = ["Agent", "Task", "LocationPing", "Report"]
