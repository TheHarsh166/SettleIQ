import hashlib
import uuid
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.exception import Exception as ReconException
from app.models.exception import ExceptionHistory, ExceptionOccurrence
from app.models.reconciliation import ReconciliationResult
from app.schemas.exception import ExceptionUpdate

HIGH_IMPACT_THRESHOLD = Decimal("10000.00")
CRITICAL_IMPACT_THRESHOLD = Decimal("50000.00")

ALLOWED_STATUS_TRANSITIONS: dict[str, set[str]] = {
    "OPEN": {"INVESTIGATING", "RESOLVED", "DISMISSED"},
    "INVESTIGATING": {"OPEN", "RESOLVED", "DISMISSED"},
    "RESOLVED": {"OPEN"},
    "DISMISSED": {"OPEN"},
}


class ExceptionNotFoundError(Exception):
    """Raised when an exception does not exist."""


class InvalidTransitionError(Exception):
    """Raised when an exception status transition is invalid."""


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def compute_fingerprint(result: ReconciliationResult) -> str:
    parts = [
        result.result_status,
        str(result.payment_id or ""),
        str(result.gateway_transaction_id or ""),
        str(result.settlement_record_id or ""),
    ]
    raw = "|".join(parts)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def classify_severity(
    result_status: str,
    expected_amount: Decimal | None,
    actual_amount: Decimal | None,
) -> str:
    impact = max(
        expected_amount or Decimal("0.00"),
        actual_amount or Decimal("0.00"),
    )
    if result_status in {"DUPLICATE", "MISMATCHED"}:
        if impact >= CRITICAL_IMPACT_THRESHOLD:
            return "CRITICAL"
        if impact >= HIGH_IMPACT_THRESHOLD:
            return "HIGH"
        return "MEDIUM"
    if result_status in {"MISSING_GATEWAY", "UNKNOWN_GATEWAY", "UNKNOWN_SETTLEMENT"}:
        return "HIGH" if impact >= HIGH_IMPACT_THRESHOLD else "MEDIUM"
    if result_status == "MISSING_SETTLEMENT":
        return "MEDIUM" if impact >= HIGH_IMPACT_THRESHOLD else "LOW"
    return "LOW"


def _build_description(result: ReconciliationResult) -> str:
    reason = ""
    if isinstance(result.evidence, dict):
        reason = str(result.evidence.get("reason", "")).strip()
    return reason or f"Reconciliation discrepancy classified as {result.result_status}"


def process_reconciliation_exceptions(db: Session, run_id: uuid.UUID) -> int:
    results = list(
        db.execute(
            select(ReconciliationResult).where(
                ReconciliationResult.run_id == run_id,
                ReconciliationResult.result_status != "MATCHED",
            )
        )
        .scalars()
        .all()
    )

    created_count = 0
    for result in results:
        fp = compute_fingerprint(result)
        existing = db.execute(
            select(ReconException).where(ReconException.fingerprint == fp)
        ).scalar_one_or_none()

        if existing is None:
            severity = classify_severity(
                result.result_status,
                result.expected_amount,
                result.actual_amount,
            )
            exc = ReconException(
                fingerprint=fp,
                exception_type=result.result_status,
                severity=severity,
                status="OPEN",
                description=_build_description(result),
            )
            db.add(exc)
            db.flush()

            db.add(
                ExceptionHistory(
                    exception_id=exc.id,
                    old_status=None,
                    new_status="OPEN",
                    old_severity=None,
                    new_severity=severity,
                    changed_by="SYSTEM",
                    notes="Exception created from reconciliation result",
                )
            )
            db.add(
                ExceptionOccurrence(
                    exception_id=exc.id,
                    reconciliation_result_id=result.id,
                )
            )
            created_count += 1
        else:
            already_linked = db.execute(
                select(ExceptionOccurrence.id).where(
                    ExceptionOccurrence.exception_id == existing.id,
                    ExceptionOccurrence.reconciliation_result_id == result.id,
                )
            ).scalar_one_or_none()
            if already_linked is None:
                db.add(
                    ExceptionOccurrence(
                        exception_id=existing.id,
                        reconciliation_result_id=result.id,
                    )
                )

            if existing.status in {"RESOLVED", "DISMISSED"}:
                old_status = existing.status
                existing.status = "OPEN"
                existing.resolved_at = None
                db.add(
                    ExceptionHistory(
                        exception_id=existing.id,
                        old_status=old_status,
                        new_status="OPEN",
                        old_severity=existing.severity,
                        new_severity=existing.severity,
                        changed_by="SYSTEM",
                        notes="Reopened due to recurring discrepancy",
                    )
                )

    return created_count


def list_exceptions(
    db: Session,
    *,
    status: str | None = None,
    severity: str | None = None,
    exception_type: str | None = None,
    offset: int = 0,
    limit: int = 20,
) -> list[ReconException]:
    stmt = select(ReconException)
    if status:
        stmt = stmt.where(ReconException.status == status)
    if severity:
        stmt = stmt.where(ReconException.severity == severity)
    if exception_type:
        stmt = stmt.where(ReconException.exception_type == exception_type)

    stmt = (
        stmt.order_by(ReconException.created_at.desc(), ReconException.id.desc())
        .offset(max(offset, 0))
        .limit(min(max(limit, 1), 100))
    )
    return list(db.execute(stmt).scalars().all())


def get_exception_by_id(
    db: Session,
    exception_id: uuid.UUID,
) -> ReconException | None:
    return db.execute(
        select(ReconException).where(ReconException.id == exception_id)
    ).scalar_one_or_none()


def list_exception_history(
    db: Session,
    exception_id: uuid.UUID,
) -> list[ExceptionHistory] | None:
    if get_exception_by_id(db, exception_id) is None:
        return None
    stmt = (
        select(ExceptionHistory)
        .where(ExceptionHistory.exception_id == exception_id)
        .order_by(ExceptionHistory.created_at.asc(), ExceptionHistory.id.asc())
    )
    return list(db.execute(stmt).scalars().all())


def list_exception_occurrences(
    db: Session,
    exception_id: uuid.UUID,
) -> list[ExceptionOccurrence] | None:
    if get_exception_by_id(db, exception_id) is None:
        return None
    stmt = (
        select(ExceptionOccurrence)
        .where(ExceptionOccurrence.exception_id == exception_id)
        .order_by(
            ExceptionOccurrence.detected_at.desc(),
            ExceptionOccurrence.id.desc(),
        )
    )
    return list(db.execute(stmt).scalars().all())


def update_exception(
    db: Session,
    exception_id: uuid.UUID,
    payload: ExceptionUpdate,
    changed_by: str = "OPERATOR",
) -> ReconException:
    exc = get_exception_by_id(db, exception_id)
    if exc is None:
        raise ExceptionNotFoundError("Exception not found")

    old_status = exc.status
    old_severity = exc.severity

    if payload.status is not None and payload.status != old_status:
        allowed = ALLOWED_STATUS_TRANSITIONS.get(old_status, set())
        if payload.status not in allowed:
            raise InvalidTransitionError(
                f"Cannot transition exception from {old_status} to {payload.status}"
            )
        exc.status = payload.status
        if payload.status in {"RESOLVED", "DISMISSED"}:
            exc.resolved_at = _utc_now()
        else:
            exc.resolved_at = None

    if payload.severity is not None:
        exc.severity = payload.severity

    if exc.status != old_status or exc.severity != old_severity or payload.notes:
        db.add(
            ExceptionHistory(
                exception_id=exc.id,
                old_status=old_status,
                new_status=exc.status,
                old_severity=old_severity,
                new_severity=exc.severity,
                changed_by=changed_by,
                notes=payload.notes,
            )
        )

    db.commit()
    db.refresh(exc)
    return exc
