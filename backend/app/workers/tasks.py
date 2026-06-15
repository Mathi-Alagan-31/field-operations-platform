"""
Celery tasks. Currently: async report generation.

THE STORY THIS IMPLEMENTS:
  v1 (wrong): the report query ran inside the FastAPI handler. On a real dataset
              it took 4-30s, blocked the worker, and timed out under load.
  v2 (this):  POST /reports inserts a QUEUED row and dispatches this task, which
              returns a task_id in <10ms. The worker does the heavy lifting and
              flips the row to COMPLETED. The client polls GET /reports/{id}.

The aggregation deliberately touches the high-volume location_pings table and uses
GROUP BY — exactly the kind of query that benefits from idx_location_agent_time and
that you'd never want inline in a request handler.
"""
import csv
import io
import os
from datetime import datetime, timedelta, timezone

import boto3
from sqlalchemy import func, select

from app.core.config import settings
from app.models.enums import ReportStatus, ReportType
from app.models.location import LocationPing
from app.models.report import Report
from app.workers.celery_app import celery_app
from app.workers.db_sync import SyncSessionLocal


def _aggregate_daily_activity(session, since: datetime) -> list[dict]:
    """Per-agent ping count + first/last ping since `since`. Heavy GROUP BY scan."""
    stmt = (
        select(
            LocationPing.agent_id,
            func.count().label("ping_count"),
            func.min(LocationPing.recorded_at).label("first_ping"),
            func.max(LocationPing.recorded_at).label("last_ping"),
        )
        .where(LocationPing.recorded_at >= since)
        .group_by(LocationPing.agent_id)
        .order_by(LocationPing.agent_id)
    )
    rows = session.execute(stmt).all()
    return [
        {
            "agent_id": r.agent_id,
            "ping_count": r.ping_count,
            "first_ping": r.first_ping.isoformat() if r.first_ping else "",
            "last_ping": r.last_ping.isoformat() if r.last_ping else "",
        }
        for r in rows
    ]


def _write_csv(rows: list[dict], fieldnames: list[str]) -> str:
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=fieldnames)
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue()


def _persist(report_id: int, csv_text: str) -> str:
    """Upload to S3 if configured, else write to a local ./reports dir. Returns a URL/path."""
    filename = f"report_{report_id}.csv"
    if settings.REPORTS_BUCKET:
        s3 = boto3.client("s3", region_name=settings.AWS_REGION)
        key = f"reports/{filename}"
        s3.put_object(Bucket=settings.REPORTS_BUCKET, Key=key, Body=csv_text.encode("utf-8"))
        return f"s3://{settings.REPORTS_BUCKET}/{key}"
    os.makedirs("reports", exist_ok=True)
    path = os.path.join("reports", filename)
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(csv_text)
    return path


@celery_app.task(name="app.workers.tasks.generate_report", bind=True)
def generate_report(self, report_id: int) -> dict:
    """
    Generate one report end to end. `bind=True` gives us `self` (the task instance)
    if we later want retries (self.retry(...)).
    """
    session = SyncSessionLocal()
    try:
        report = session.get(Report, report_id)
        if report is None:
            return {"report_id": report_id, "status": "missing"}

        # Mark in-progress so a poller sees movement.
        report.status = ReportStatus.PROCESSING
        session.commit()

        # ── do the heavy work ──
        since = datetime.now(timezone.utc) - timedelta(days=1)
        if report.type == ReportType.DAILY_ACTIVITY:
            rows = _aggregate_daily_activity(session, since)
            csv_text = _write_csv(rows, ["agent_id", "ping_count", "first_ping", "last_ping"])
        else:
            # COVERAGE etc. — stubbed; same pattern, different query.
            rows = _aggregate_daily_activity(session, since)
            csv_text = _write_csv(rows, ["agent_id", "ping_count", "first_ping", "last_ping"])

        result_url = _persist(report_id, csv_text)

        # ── mark complete ──
        report.status = ReportStatus.COMPLETED
        report.result_url = result_url
        report.completed_at = datetime.now(timezone.utc)
        session.commit()
        return {"report_id": report_id, "status": "completed", "result_url": result_url, "rows": len(rows)}

    except Exception as exc:  # noqa: BLE001 — we want to record ANY failure on the row
        session.rollback()
        report = session.get(Report, report_id)
        if report is not None:
            report.status = ReportStatus.FAILED
            report.error = str(exc)[:2000]
            session.commit()
        raise  # re-raise so Celery marks the task FAILED too
    finally:
        session.close()
