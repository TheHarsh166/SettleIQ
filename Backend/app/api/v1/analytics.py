from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.analytics import (
    AnalyticsOverviewResponse,
    ExceptionAnalyticsResponse,
    ReconciliationAnalyticsResponse,
)
from app.services import analytics_service

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/reconciliation", response_model=ReconciliationAnalyticsResponse)
def reconciliation_analytics(
    db: Session = Depends(get_db),
) -> ReconciliationAnalyticsResponse:
    return analytics_service.get_reconciliation_analytics(db)


@router.get("/exceptions", response_model=ExceptionAnalyticsResponse)
def exception_analytics(
    db: Session = Depends(get_db),
) -> ExceptionAnalyticsResponse:
    return analytics_service.get_exception_analytics(db)


@router.get("/overview", response_model=AnalyticsOverviewResponse)
def analytics_overview(
    db: Session = Depends(get_db),
) -> AnalyticsOverviewResponse:
    return analytics_service.get_analytics_overview(db)
