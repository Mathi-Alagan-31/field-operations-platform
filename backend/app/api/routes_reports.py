"""Report routes — the async-job API surface."""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_agent
from app.models.agent import Agent
from app.schemas.report import ReportCreate, ReportOut
from app.services import report_service

router = APIRouter(prefix="/reports", tags=["reports"])


@router.post("", response_model=ReportOut, status_code=status.HTTP_202_ACCEPTED)
async def request_report(
    payload: ReportCreate,
    current: Agent = Depends(get_current_agent),
    db: AsyncSession = Depends(get_db),
):
    """
    Kick off async report generation. Returns 202 ACCEPTED + the report row
    (status=queued). 202 is the correct code: "accepted for processing, not done."
    """
    return await report_service.create_and_dispatch(db, payload.type, current.id)


@router.get("/{report_id}", response_model=ReportOut)
async def poll_report(
    report_id: int,
    current: Agent = Depends(get_current_agent),
    db: AsyncSession = Depends(get_db),
):
    """Poll for status; once status=completed, result_url points at the artifact."""
    report = await report_service.get_report(db, report_id)
    if report is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found")
    return report
