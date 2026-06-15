"""
Report business logic: create-and-dispatch, and status lookup.

The create path is the crux of the async-job pattern:
  1. INSERT a Report row with status=QUEUED (durable record of intent).
  2. Dispatch the Celery task with .delay() (enqueue, returns immediately).
  3. Return the row to the caller — all in milliseconds.
The worker takes over from there. We deliberately commit the row BEFORE
dispatching so the task can always find its row.
"""
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.enums import ReportType
from app.models.report import Report
from app.workers.tasks import generate_report


async def create_and_dispatch(
    db: AsyncSession, report_type: ReportType, agent_id: int
) -> Report:
    report = Report(type=report_type, created_by=agent_id)
    db.add(report)
    await db.commit()
    await db.refresh(report)

    # Enqueue AFTER commit so the worker is guaranteed to see the row.
    generate_report.delay(report.id)
    return report


async def get_report(db: AsyncSession, report_id: int) -> Report | None:
    return await db.get(Report, report_id)
