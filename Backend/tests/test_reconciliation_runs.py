import unittest
import uuid
from collections.abc import Generator
from datetime import date, datetime, timezone
from decimal import Decimal
from unittest.mock import patch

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


class TestReconciliationRunsAPI(unittest.TestCase):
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

    def _seed_data(self) -> None:
        now = datetime(2026, 12, 18, 10, 0, tzinfo=timezone.utc)
        with TestingSessionLocal() as db:
            p1 = Payment(
                merchant_reference="PAY-MATCH-1",
                amount=Decimal("1000.00"),
                currency="INR",
                status="SUCCESS",
            )
            p2 = Payment(
                merchant_reference="PAY-MISS-2",
                amount=Decimal("500.00"),
                currency="INR",
                status="SUCCESS",
            )
            db.add_all([p1, p2])
            db.flush()

            gw1 = GatewayTransaction(
                payment_id=p1.id,
                merchant_transaction_id="TXN-MATCH-1",
                payu_transaction_id="MIH-MATCH-1",
                amount=Decimal("1000.00"),
                currency="INR",
                status="SUCCESS",
                transaction_time=now,
            )
            batch = SettlementBatch(
                batch_reference="BATCH-TEST-1",
                settlement_date=date(2026, 12, 18),
                status="COMPLETED",
            )
            db.add_all([gw1, batch])
            db.flush()

            rec1 = SettlementRecord(
                batch_id=batch.id,
                gateway_transaction_reference="MIH-MATCH-1",
                merchant_reference="PAY-MATCH-1",
                gross_amount=Decimal("1000.00"),
                fee_amount=Decimal("20.00"),
                tax_amount=Decimal("3.60"),
                net_amount=Decimal("976.40"),
                currency="INR",
                settled_at=now,
            )
            db.add(rec1)
            db.commit()

    def test_trigger_run_persists_results_and_updates_counters(self) -> None:
        self._seed_data()

        res = self.client.post("/api/v1/reconciliation/runs")
        self.assertEqual(res.status_code, 201)
        run = res.json()
        self.assertEqual(run["status"], "COMPLETED")
        self.assertEqual(run["total_results"], 2)
        self.assertEqual(run["matched_count"], 1)
        self.assertEqual(run["exception_count"], 1)
        self.assertIsNotNone(run["completed_at"])

        # List runs & get run by ID
        list_res = self.client.get("/api/v1/reconciliation/runs")
        self.assertEqual(list_res.status_code, 200)
        self.assertEqual(len(list_res.json()), 1)

        get_res = self.client.get(f"/api/v1/reconciliation/runs/{run['id']}")
        self.assertEqual(get_res.status_code, 200)
        self.assertEqual(get_res.json()["id"], run["id"])

        # Paginated results
        results_res = self.client.get(
            f"/api/v1/reconciliation/runs/{run['id']}/results?offset=0&limit=1"
        )
        self.assertEqual(results_res.status_code, 200)
        self.assertEqual(len(results_res.json()), 1)

        # 404 for nonexistent run
        self.assertEqual(
            self.client.get(f"/api/v1/reconciliation/runs/{uuid.uuid4()}").status_code,
            404,
        )

    @patch(
        "app.services.reconciliation_service.reconcile_records",
        side_effect=RuntimeError("Engine failure"),
    )
    def test_failed_run_marks_status_failed(self, _mock_engine) -> None:
        with self.assertRaises(RuntimeError):
            self.client.post("/api/v1/reconciliation/runs")

        runs = self.client.get("/api/v1/reconciliation/runs").json()
        self.assertEqual(len(runs), 1)
        self.assertEqual(runs[0]["status"], "FAILED")
        self.assertIsNotNone(runs[0]["completed_at"])


if __name__ == "__main__":
    unittest.main()
