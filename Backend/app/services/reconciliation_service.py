import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.payment import GatewayTransaction, Payment
from app.models.reconciliation import ReconciliationResult, ReconciliationRun
from app.models.refund import Refund
from app.models.settlement import SettlementRecord
from app.schemas.reconciliation import (
    GatewayTransactionInput,
    PaymentInput,
    RefundInput,
    SettlementRecordInput,
)
from app.services.exception_service import process_reconciliation_exceptions
from app.services.reconciliation_engine import reconcile_records


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def trigger_reconciliation_run(db: Session) -> ReconciliationRun:
    run = ReconciliationRun(status="RUNNING")
    db.add(run)
    db.commit()
    db.refresh(run)

    try:
        payments = [
            PaymentInput(
                id=p.id,
                merchant_reference=p.merchant_reference,
                amount=p.amount,
                currency=p.currency,
                status=p.status,
            )
            for p in db.execute(select(Payment)).scalars().all()
        ]
        gateway_transactions = [
            GatewayTransactionInput(
                id=g.id,
                payment_id=g.payment_id,
                merchant_transaction_id=g.merchant_transaction_id,
                payu_transaction_id=g.payu_transaction_id,
                amount=g.amount,
                currency=g.currency,
                status=g.status,
                transaction_time=g.transaction_time,
            )
            for g in db.execute(select(GatewayTransaction)).scalars().all()
        ]
        settlement_records = [
            SettlementRecordInput(
                id=s.id,
                gateway_transaction_reference=s.gateway_transaction_reference,
                merchant_reference=s.merchant_reference,
                gross_amount=s.gross_amount,
                fee_amount=s.fee_amount,
                tax_amount=s.tax_amount,
                net_amount=s.net_amount,
                currency=s.currency,
                settled_at=s.settled_at,
            )
            for s in db.execute(select(SettlementRecord)).scalars().all()
        ]
        refunds = [
            RefundInput(
                id=r.id,
                payment_id=r.payment_id,
                amount=r.amount,
                status=r.status,
            )
            for r in db.execute(select(Refund)).scalars().all()
        ]

        outcomes = reconcile_records(
            payments=payments,
            gateway_transactions=gateway_transactions,
            settlement_records=settlement_records,
            refunds=refunds,
        )

        result_rows = [
            ReconciliationResult(
                run_id=run.id,
                payment_id=o.payment_id,
                gateway_transaction_id=o.gateway_transaction_id,
                settlement_record_id=o.settlement_record_id,
                result_status=o.result_status,
                expected_amount=o.expected_amount,
                actual_amount=o.actual_amount,
                evidence=o.evidence,
            )
            for o in outcomes
        ]
        if result_rows:
            db.add_all(result_rows)
            db.flush()

        process_reconciliation_exceptions(db, run.id)

        matched_count = sum(1 for o in outcomes if o.result_status == "MATCHED")
        total_results = len(outcomes)

        run.total_results = total_results
        run.matched_count = matched_count
        run.exception_count = total_results - matched_count
        run.status = "COMPLETED"
        run.completed_at = _utc_now()

        db.commit()
        db.refresh(run)
        return run
    except Exception:
        db.rollback()
        failed_run = db.get(ReconciliationRun, run.id)
        if failed_run is not None:
            failed_run.status = "FAILED"
            failed_run.completed_at = _utc_now()
            db.commit()
        raise


def list_runs(
    db: Session,
    offset: int = 0,
    limit: int = 20,
) -> list[ReconciliationRun]:
    safe_offset = max(offset, 0)
    safe_limit = min(max(limit, 1), 100)
    stmt = (
        select(ReconciliationRun)
        .order_by(ReconciliationRun.started_at.desc(), ReconciliationRun.id.desc())
        .offset(safe_offset)
        .limit(safe_limit)
    )
    return list(db.execute(stmt).scalars().all())


def get_run_by_id(
    db: Session,
    run_id: uuid.UUID,
) -> ReconciliationRun | None:
    return db.execute(
        select(ReconciliationRun).where(ReconciliationRun.id == run_id)
    ).scalar_one_or_none()


def list_run_results(
    db: Session,
    run_id: uuid.UUID,
    offset: int = 0,
    limit: int = 50,
) -> list[ReconciliationResult] | None:
    exists = db.execute(
        select(ReconciliationRun.id).where(ReconciliationRun.id == run_id)
    ).scalar_one_or_none()
    if exists is None:
        return None

    safe_offset = max(offset, 0)
    safe_limit = min(max(limit, 1), 100)
    stmt = (
        select(ReconciliationResult)
        .where(ReconciliationResult.run_id == run_id)
        .order_by(ReconciliationResult.created_at.asc(), ReconciliationResult.id.asc())
        .offset(safe_offset)
        .limit(safe_limit)
    )
    return list(db.execute(stmt).scalars().all())
