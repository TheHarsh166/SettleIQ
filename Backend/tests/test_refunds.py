import unittest
import uuid
from collections.abc import Generator
from decimal import Decimal
from unittest.mock import MagicMock, patch

import httpx
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.session import get_db
from app.main import app
from app.models.payment import GatewayTransaction, Payment
from app.models.refund import Refund

TEST_DATABASE_URL = "sqlite:///:memory:"
TEST_KEY = "test_key_123"
TEST_SALT = "test_salt_secret"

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


def _mock_httpx_response(payload: dict) -> MagicMock:
    resp = MagicMock()
    resp.raise_for_status.return_value = None
    resp.json.return_value = payload
    return resp


class TestRefundAPI(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        Payment.__table__.create(bind=test_engine)
        GatewayTransaction.__table__.create(bind=test_engine)
        Refund.__table__.create(bind=test_engine)
        app.dependency_overrides[get_db] = override_get_db
        cls.client = TestClient(app)

    @classmethod
    def tearDownClass(cls) -> None:
        app.dependency_overrides.clear()
        Refund.__table__.drop(bind=test_engine)
        GatewayTransaction.__table__.drop(bind=test_engine)
        Payment.__table__.drop(bind=test_engine)
        test_engine.dispose()

    def setUp(self) -> None:
        with TestingSessionLocal() as db:
            db.query(Refund).delete()
            db.query(GatewayTransaction).delete()
            db.query(Payment).delete()
            db.commit()

    def _create_captured_payment(
        self, amount: Decimal = Decimal("500.00"), status: str = "SUCCESS"
    ) -> str:
        with TestingSessionLocal() as db:
            payment = Payment(
                merchant_reference=f"PAY-{uuid.uuid4().hex[:8]}",
                amount=amount,
                currency="INR",
                status=status,
            )
            db.add(payment)
            db.flush()
            if status == "SUCCESS":
                attempt = GatewayTransaction(
                    payment_id=payment.id,
                    merchant_transaction_id=f"TXN-{uuid.uuid4().hex[:8]}",
                    payu_transaction_id="MIH999001",
                    amount=amount,
                    currency="INR",
                    status="SUCCESS",
                )
                db.add(attempt)
            db.commit()
            return str(payment.id)

    @patch("app.services.refund_service.settings.PAYU_MERCHANT_SALT", TEST_SALT)
    @patch("app.services.refund_service.settings.PAYU_MERCHANT_KEY", TEST_KEY)
    @patch("app.services.refund_service.httpx.post")
    def test_full_refund_and_status_verification(self, mock_post: MagicMock) -> None:
        payment_id = self._create_captured_payment(Decimal("500.00"))
        mock_post.return_value = _mock_httpx_response(
            {"status": 1, "request_id": "PAYU-REF-1"}
        )

        res = self.client.post(
            f"/api/v1/payments/{payment_id}/refunds",
            json={"amount": "500.00"},
        )
        self.assertEqual(res.status_code, 201)
        refund_data = res.json()
        self.assertEqual(refund_data["status"], "PENDING")
        self.assertEqual(refund_data["payu_refund_id"], "PAYU-REF-1")
        # Payment remains SUCCESS while refund is PENDING
        self.assertEqual(
            self.client.get(f"/api/v1/payments/{payment_id}").json()["status"],
            "SUCCESS",
        )

        # Verify refund succeeds
        mock_post.return_value = _mock_httpx_response(
            {
                "status": 1,
                "transaction_details": {"PAYU-REF-1": {"status": "success"}},
            }
        )
        v_res = self.client.post(f"/api/v1/refunds/{refund_data['id']}/verify")
        self.assertEqual(v_res.status_code, 200)
        self.assertEqual(v_res.json()["status"], "SUCCESS")
        self.assertEqual(
            self.client.get(f"/api/v1/payments/{payment_id}").json()["status"],
            "REFUNDED",
        )

    @patch("app.services.refund_service.settings.PAYU_MERCHANT_SALT", TEST_SALT)
    @patch("app.services.refund_service.settings.PAYU_MERCHANT_KEY", TEST_KEY)
    @patch("app.services.refund_service.httpx.post")
    def test_partial_refunds_and_excess_rejection(self, mock_post: MagicMock) -> None:
        payment_id = self._create_captured_payment(Decimal("500.00"))
        mock_post.side_effect = [
            _mock_httpx_response({"status": 1, "request_id": "PAYU-REF-1"}),
            _mock_httpx_response(
                {"status": 1, "transaction_details": {"PAYU-REF-1": {"status": "success"}}}
            ),
            _mock_httpx_response({"status": 1, "request_id": "PAYU-REF-2"}),
        ]

        r1 = self.client.post(
            f"/api/v1/payments/{payment_id}/refunds",
            json={"amount": "200.00"},
        )
        self.assertEqual(r1.status_code, 201)
        self.client.post(f"/api/v1/refunds/{r1.json()['id']}/verify")
        self.assertEqual(
            self.client.get(f"/api/v1/payments/{payment_id}").json()["status"],
            "PARTIALLY_REFUNDED",
        )

        # Second partial refund
        r2 = self.client.post(
            f"/api/v1/payments/{payment_id}/refunds",
            json={"amount": "200.00"},
        )
        self.assertEqual(r2.status_code, 201)

        # Excess refund (remaining is 100.00, requesting 150.00)
        excess = self.client.post(
            f"/api/v1/payments/{payment_id}/refunds",
            json={"amount": "150.00"},
        )
        self.assertEqual(excess.status_code, 400)

    @patch("app.services.refund_service.settings.PAYU_MERCHANT_SALT", TEST_SALT)
    @patch("app.services.refund_service.settings.PAYU_MERCHANT_KEY", TEST_KEY)
    def test_reject_unsuccessful_payment_and_invalid_payload(self) -> None:
        pending_id = self._create_captured_payment(Decimal("100.00"), status="PENDING")
        res = self.client.post(
            f"/api/v1/payments/{pending_id}/refunds",
            json={"amount": "50.00"},
        )
        self.assertEqual(res.status_code, 400)

        # Client cannot set status
        bad_payload = self.client.post(
            f"/api/v1/payments/{pending_id}/refunds",
            json={"amount": "50.00", "status": "SUCCESS"},
        )
        self.assertEqual(bad_payload.status_code, 422)

    @patch("app.services.refund_service.settings.PAYU_MERCHANT_SALT", TEST_SALT)
    @patch("app.services.refund_service.settings.PAYU_MERCHANT_KEY", TEST_KEY)
    @patch("app.services.refund_service.httpx.post")
    def test_payu_api_rejection_and_network_failure(self, mock_post: MagicMock) -> None:
        payment_id = self._create_captured_payment(Decimal("300.00"))

        # Explicit PayU rejection marks refund FAILED so amount is freed
        mock_post.return_value = _mock_httpx_response({"status": 0, "msg": "Rejected"})
        r1 = self.client.post(
            f"/api/v1/payments/{payment_id}/refunds",
            json={"amount": "300.00"},
        )
        self.assertEqual(r1.status_code, 201)
        self.assertEqual(r1.json()["status"], "FAILED")

        # Network error keeps refund PENDING
        mock_post.side_effect = httpx.ConnectError("timeout")
        r2 = self.client.post(
            f"/api/v1/payments/{payment_id}/refunds",
            json={"amount": "300.00"},
        )
        self.assertEqual(r2.status_code, 201)
        self.assertEqual(r2.json()["status"], "PENDING")


if __name__ == "__main__":
    unittest.main()
