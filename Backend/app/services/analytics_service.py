from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.exception import Exception as ReconException
from app.models.exception import ExceptionOccurrence
from app.models.reconciliation import ReconciliationResult, ReconciliationRun
from app.schemas.analytics import (
    AnalyticsOverviewResponse,
    ExceptionAnalyticsResponse,
    ReconciliationAnalyticsResponse,
)


def get_reconciliation_analytics(db: Session) -> ReconciliationAnalyticsResponse:
    total_runs = db.execute(select(func.count(ReconciliationRun.id))).scalar_one()

    status_rows = db.execute(
        select(
            ReconciliationResult.result_status,
            func.count(ReconciliationResult.id),
        ).group_by(ReconciliationResult.result_status)
    ).all()
    counts = {row[0]: int(row[1]) for row in status_rows}
    total_records = sum(counts.values())

    completed_runs = db.execute(
        select(ReconciliationRun.started_at, ReconciliationRun.completed_at).where(
            ReconciliationRun.status == "COMPLETED",
            ReconciliationRun.completed_at.is_not(None),
        )
    ).all()
    if completed_runs:
        durations = [
            (completed - started).total_seconds()
            for started, completed in completed_runs
            if completed is not None and started is not None
        ]
        avg_duration = sum(durations) / len(durations) if durations else None
    else:
        avg_duration = None

    avg_per_run = (total_records / total_runs) if total_runs > 0 else 0.0

    return ReconciliationAnalyticsResponse(
        total_runs=int(total_runs),
        total_records_processed=total_records,
        matched_records=counts.get("MATCHED", 0),
        mismatched_records=counts.get("MISMATCHED", 0),
        missing_gateway_records=counts.get("MISSING_GATEWAY", 0),
        missing_settlement_records=counts.get("MISSING_SETTLEMENT", 0),
        duplicate_records=counts.get("DUPLICATE", 0),
        unknown_gateway_records=counts.get("UNKNOWN_GATEWAY", 0),
        unknown_settlement_records=counts.get("UNKNOWN_SETTLEMENT", 0),
        avg_run_duration_seconds=avg_duration,
        avg_records_per_run=avg_per_run,
    )


def get_exception_analytics(db: Session) -> ExceptionAnalyticsResponse:
    status_rows = db.execute(
        select(ReconException.status, func.count(ReconException.id)).group_by(
            ReconException.status
        )
    ).all()
    status_counts = {row[0]: int(row[1]) for row in status_rows}
    total_exceptions = sum(status_counts.values())

    severity_rows = db.execute(
        select(ReconException.severity, func.count(ReconException.id)).group_by(
            ReconException.severity
        )
    ).all()
    severity_dist = {row[0]: int(row[1]) for row in severity_rows}

    type_rows = db.execute(
        select(ReconException.exception_type, func.count(ReconException.id)).group_by(
            ReconException.exception_type
        )
    ).all()
    type_dist = {row[0]: int(row[1]) for row in type_rows}

    recurring_subq = (
        select(ExceptionOccurrence.exception_id)
        .group_by(ExceptionOccurrence.exception_id)
        .having(func.count(ExceptionOccurrence.id) > 1)
        .subquery()
    )
    recurring_count = db.execute(
        select(func.count()).select_from(recurring_subq)
    ).scalar_one()

    return ExceptionAnalyticsResponse(
        total_exceptions=total_exceptions,
        open_exceptions=status_counts.get("OPEN", 0),
        investigating_exceptions=status_counts.get("INVESTIGATING", 0),
        resolved_exceptions=status_counts.get("RESOLVED", 0),
        dismissed_exceptions=status_counts.get("DISMISSED", 0),
        recurring_exceptions=int(recurring_count),
        severity_distribution=severity_dist,
        exception_type_distribution=type_dist,
    )


def get_analytics_overview(db: Session) -> AnalyticsOverviewResponse:
    return AnalyticsOverviewResponse(
        reconciliation=get_reconciliation_analytics(db),
        exceptions=get_exception_analytics(db),
    )
