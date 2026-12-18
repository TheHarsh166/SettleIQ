import unittest
from collections.abc import Generator
from datetime import date, datetime, timezone
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.session import get_db
from app.main import app
from app.models.exception import Exception as ReconException
from app.models.exception import ExceptionHistory, ExceptionOccurrence
from app.models.payment import GatewayTransaction, Payment
from app.models.reconciliation import ReconciliationResult, ReconciliationRun
from app.models.refund import Refund
from app.models.settlement import SettlementBatch, SettlementRecord
from app.schemas.reconciliation import (
    GatewayTransactionInput,
    PaymentInput,
    SettlementRecordInput,
)
from app.services.reconciliation_engine import reconcile_records

TEST_DATABASE_URL = "sqlite:///:memory:"

test_engine = create_engine(
    TEST_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(
    bind=test_engine,
    autoflush=False,
    expire_on_commit=False,
)


def override_get_db() -> Generator[Session, None, None]:
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


class TestExceptionsAndAnalyticsAPI(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        for model in (
            Payment,
            GatewayTransaction,
            Refund,
            SettlementBatch,
            SettlementRecord,
            ReconciliationRun,
            ReconciliationResult,
            ReconException,
            ExceptionOccurrence,
            ExceptionHistory,
        ):
            model.__table__.create(bind=test_engine)
        app.dependency_overrides[get_db] = override_get_db
        cls.client = TestClient(app)

    @classmethod
    def tearDownClass(cls) -> None:
        app.dependency_overrides.clear()
        for model in (
            ExceptionHistory,
            ExceptionOccurrence,
            ReconException,
            ReconciliationResult,
            ReconciliationRun,
            SettlementRecord,
            SettlementBatch,
            Refund,
            GatewayTransaction,
            Payment,
        ):
            model.__table__.drop(bind=test_engine)
        test_engine.dispose()

    def setUp(self) -> None:
        with TestingSessionLocal() as db:
            for model in (
                ExceptionHistory,
                ExceptionOccurrence,
                ReconException,
                ReconciliationResult,
                ReconciliationRun,
                SettlementRecord,
                SettlementBatch,
                Refund,
                GatewayTransaction,
                Payment,
            ):
                db.query(model).delete()
            db.commit()

    def _seed_discrepancy(self) -> None:
        now = datetime(2026, 12, 18, 10, 0, tzinfo=timezone.utc)
        with TestingSessionLocal() as db:
            p_ok = Payment(
                merchant_reference="PAY-OK",
                amount=Decimal("1000.00"),
                currency="INR",
                status="SUCCESS",
            )
            p_miss = Payment(
                merchant_reference="PAY-MISS",
                amount=Decimal("15000.00"),
                currency="INR",
                status="SUCCESS",
            )
            db.add_all([p_ok, p_miss])
            db.flush()

            gw_ok = GatewayTransaction(
                payment_id=p_ok.id,
                merchant_transaction_id="TXN-OK",
                payu_transaction_id="MIH-OK",
                amount=Decimal("1000.00"),
                currency="INR",
                status="SUCCESS",
                transaction_time=now,
            )
            batch = SettlementBatch(
                batch_reference="BATCH-1",
                settlement_date=date(2026, 12, 18),
                status="COMPLETED",
            )
            db.add_all([gw_ok, batch])
            db.flush()

            rec_ok = SettlementRecord(
                batch_id=batch.id,
                gateway_transaction_reference="MIH-OK",
                merchant_reference="PAY-OK",
                gross_amount=Decimal("1000.00"),
                fee_amount=Decimal("20.00"),
                tax_amount=Decimal("3.60"),
                net_amount=Decimal("976.40"),
                currency="INR",
                settled_at=now,
            )
            db.add(rec_ok)
            db.commit()

    def test_exception_creation_dedup_lifecycle_and_analytics(self) -> None:
        self._seed_discrepancy()

        # Run 1: creates 1 exception (MISSING_GATEWAY, HIGH severity for 15000.00)
        r1 = self.client.post("/api/v1/reconciliation/runs")
        self.assertEqual(r1.status_code, 201)

        excs = self.client.get("/api/v1/exceptions?status=OPEN&severity=HIGH").json()
        self.assertEqual(len(excs), 1)
        exc_id = excs[0]["id"]
        self.assertEqual(excs[0]["exception_type"], "MISSING_GATEWAY")
        self.assertNotIn("fingerprint", excs[0])

        # Operator resolves the exception
        patch_res = self.client.patch(
            f"/api/v1/exceptions/{exc_id}",
            json={"status": "RESOLVED", "notes": "Checked with ops"},
        )
        self.assertEqual(patch_res.status_code, 200)
        self.assertEqual(patch_res.json()["status"], "RESOLVED")

        # Invalid status update rejected
        bad_patch = self.client.patch(
            f"/api/v1/exceptions/{exc_id}",
            json={"status": "INVALID_STATUS"},
        )
        self.assertEqual(bad_patch.status_code, 422)

        # Run 2: same discrepancy recurs -> reuses fingerprint, links 2nd occurrence, reopens to OPEN
        r2 = self.client.post("/api/v1/reconciliation/runs")
        self.assertEqual(r2.status_code, 201)

        excs_after = self.client.get("/api/v1/exceptions").json()
        self.assertEqual(len(excs_after), 1)
        self.assertEqual(excs_after[0]["status"], "OPEN")

        occurrences = self.client.get(
            f"/api/v1/exceptions/{exc_id}/occurrences"
        ).json()
        self.assertEqual(len(occurrences), 2)

        history = self.client.get(f"/api/v1/exceptions/{exc_id}/history").json()
        self.assertEqual(len(history), 3)  # OPEN -> RESOLVED -> OPEN

        # Analytics
        overview = self.client.get("/api/v1/analytics/overview").json()
        self.assertEqual(overview["reconciliation"]["total_runs"], 2)
        self.assertEqual(overview["reconciliation"]["matched_records"], 2)
        self.assertEqual(overview["reconciliation"]["missing_gateway_records"], 2)
        self.assertEqual(overview["exceptions"]["total_exceptions"], 1)
        self.assertEqual(overview["exceptions"]["recurring_exceptions"], 1)

    def test_synthetic_dataset_evaluation_accuracy(self) -> None:
        now = datetime(2026, 12, 18, 10, 0, tzinfo=timezone.utc)
        p1 = PaymentInput(
            id=uuid.uuid4() if False else __import__("uuid").uuid4(),
            merchant_reference="SYN-1",
            amount=Decimal("100.00"),
            currency="INR",
            status="SUCCESS",
        )
        gw1 = GatewayTransactionInput(
            id=__import__("uuid").uuid4(),
            payment_id=p1.id,
            merchant_transaction_id="TXN-SYN-1",
            payu_transaction_id="MIH-SYN-1",
            amount=Decimal("100.00"),
            currency="INR",
            status="SUCCESS",
            transaction_time=now,
        )
        s1 = SettlementRecordInput(
            id=__import__("uuid").uuid4(),
            gateway_transaction_reference="MIH-SYN-1",
            merchant_reference="SYN-1",
            gross_amount=Decimal("100.00"),
            fee_amount=Decimal("2.00"),
            tax_amount=Decimal("0.36"),
            net_amount=Decimal("97.64"),
            currency="INR",
            settled_at=now,
        )
        outcomes = reconcile_records([p1], [gw1], [s1])
        self.assertEqual(len(outcomes), 1)
        self.assertEqual(outcomes[0].result_status, "MATCHED")


if __name__ == "__main__":
    unittest.main()
