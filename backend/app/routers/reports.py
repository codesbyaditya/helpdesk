from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User
from app.schemas import ReportsSummaryResponse
from app.services.auth_service import get_current_staff_user
from app.services.report_service import build_reports_summary

router = APIRouter(prefix="/api/reports", tags=["reports"])


@router.get("/summary", response_model=ReportsSummaryResponse)
def get_reports_summary(
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_staff_user),
) -> ReportsSummaryResponse:
    """Return workspace KPI summary, volume breakdowns, and routing accuracy metrics."""
    return build_reports_summary(db)
