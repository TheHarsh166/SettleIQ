from datetime import date, datetime, timezone
from decimal import Decimal
import uuid

from sqlalchemy import inspect, text

from app.db.session import SessionLocal, engine
from app.models import (
    Exception as ReconException,
    ExceptionOccurrence,
    GatewayTransaction,
    InvestigationRun,
    Payment,
    ReconciliationResult,
    ReconciliationRun,
    SettlementBatch,
    SettlementRecord,
)

EXPECTED_TABLES = {
    "payments",
    "gateway_transactions",
    "settlement_batches",
    "settlement_records",
    "reconciliation_runs",
    "reconciliation_results",
    "exceptions",
    "exception_occurrences",
    "exception_history",
    "investigation_runs",
    "alembic_version",
}


def verify_schema() -> None:
    inspector = inspect(engine)
    tables = set(inspector.get_table_names())
    missing = EXPECTED_TABLES - tables
    assert not missing, f"Missing tables: {missing}"
    print(f"Verified all {len(EXPECTED_TABLES)} tables exist.")

    with engine.connect() as conn:
        version = conn.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
        print(f"Alembic version: {version}")


def verify_crud_and_relationships() -> None:
    db = SessionLocal()
    try:
        suffix = uuid.uuid4().hex[:8]
        now = datetime.now(timezone.utc)

        payment = Payment(
            merchant_reference=f"ORD-{suffix}",
            amount=Decimal("1500.00"),
            currency="INR",
            status="SUCCESS",
        )
        db.add(payment)
        db.flush()

        gw1 = GatewayTransaction(
            payment_id=payment.id,
            gateway_transaction_id=f"GW-{suffix}-1",
            merchant_reference=payment.merchant_reference,
            amount=Decimal("1500.00"),
            currency="INR",
            status="SUCCESS",
            transaction_time=now,
        )
        gw2 = GatewayTransaction(
            payment_id=payment.id,
            gateway_transaction_id=f"GW-{suffix}-2",
            merchant_reference=payment.merchant_reference,
            amount=Decimal("1500.00"),
            currency="INR",
            status="FAILED",
            transaction_time=now,
        )
        db.add_all([gw1, gw2])

        batch = SettlementBatch(
            batch_reference=f"BATCH-{suffix}",
            source_file="settlement_test.csv",
            settlement_date=date.today(),
            status="COMPLETED",
        )
        db.add(batch)
        db.flush()

        record = SettlementRecord(
            batch_id=batch.id,
            gateway_transaction_reference=gw1.gateway_transaction_id,
            merchant_reference=payment.merchant_reference,
            gross_amount=Decimal("1500.00"),
            fee_amount=Decimal("30.00"),
            tax_amount=Decimal("5.40"),
            net_amount=Decimal("1464.60"),
            currency="INR",
            settled_at=now,
        )
        db.add(record)

        run = ReconciliationRun(
            status="COMPLETED",
            completed_at=now,
            total_results=1,
            matched_count=0,
            exception_count=1,
        )
        db.add(run)
        db.flush()

        result = ReconciliationResult(
            run_id=run.id,
            payment_id=payment.id,
            gateway_transaction_id=gw1.id,
            settlement_record_id=record.id,
            result_status="DUPLICATE",
            expected_amount=Decimal("1500.00"),
            actual_amount=Decimal("1500.00"),
            evidence={"gateway_count": 2},
        )
        db.add(result)
        db.flush()

        exc = ReconException(
            fingerprint=f"dup-{suffix}",
            exception_type="DUPLICATE_GATEWAY_TXN",
            severity="HIGH",
            status="OPEN",
            description="Two gateway transactions found for single payment.",
        )
        db.add(exc)
        db.flush()

        occurrence = ExceptionOccurrence(
            exception_id=exc.id,
            reconciliation_result_id=result.id,
        )
        investigation = InvestigationRun(
            exception_id=exc.id,
            status="COMPLETED",
            root_cause="Customer retried payment after timeout.",
            recommendation="Verify refund status on failed attempt.",
            confidence=Decimal("0.9200"),
            evidence={"matched_records": 1},
            model_name="gemini-2.5-flash",
            input_tokens=120,
            output_tokens=45,
            completed_at=now,
        )
        db.add_all([occurrence, investigation])
        db.flush()

        assert len(payment.gateway_transactions) == 2
        assert len(batch.records) == 1
        assert len(run.results) == 1
        assert len(exc.occurrences) == 1
        assert len(exc.investigation_runs) == 1
        assert result.evidence["gateway_count"] == 2
        print("Verified all model inserts, relationships, and persisted values.")
    finally:
        db.rollback()
        db.close()


if __name__ == "__main__":
    verify_schema()
    verify_crud_and_relationships()
