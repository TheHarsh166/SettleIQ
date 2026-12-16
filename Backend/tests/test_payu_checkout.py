import hashlib
import unittest
import uuid
from collections.abc import Generator
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.session import get_db
from app.main import app
from app.models.payment import GatewayTransaction, Payment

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


class TestPayUCheckoutAPI(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        Payment.__table__.create(bind=test_engine)
        GatewayTransaction.__table__.create(bind=test_engine)
        app.dependency_overrides[get_db] = override_get_db
        cls.client = TestClient(app)

    @classmethod
    def tearDownClass(cls) -> None:
        app.dependency_overrides.clear()
        GatewayTransaction.__table__.drop(bind=test_engine)
        Payment.__table__.drop(bind=test_engine)
        test_engine.dispose()

    def setUp(self) -> None:
        with TestingSessionLocal() as db:
            db.query(GatewayTransaction).delete()
            db.query(Payment).delete()
            db.commit()

    def _create_payment(self, amount: str = "325.50", currency: str = "INR") -> dict:
        res = self.client.post(
            "/api/v1/payments",
            json={"amount": amount, "currency": currency},
        )
        self.assertEqual(res.status_code, 201)
        return res.json()

    def _initiate_payload(self) -> dict:
        return {
            "firstname": "Harsh",
            "email": "harsh@example.com",
            "phone": "9876543210",
            "productinfo": "SettleIQ Order",
        }

    @patch("app.services.payu_service.settings.PAYU_MERCHANT_SALT", "test_salt_secret")
    @patch("app.services.payu_service.settings.PAYU_MERCHANT_KEY", "test_key_123")
    def test_initiate_checkout_success_and_hash(self) -> None:
        payment = self._create_payment(amount="325.50", currency="INR")
        res = self.client.post(
            f"/api/v1/payments/{payment['id']}/initiate",
            json=self._initiate_payload(),
        )
        self.assertEqual(res.status_code, 200)
        data = res.json()

        self.assertEqual(data["payment_id"], payment["id"])
        self.assertIn("attempt_id", data)
        self.assertEqual(data["checkout_url"], "https://test.payu.in/_payment")

        params = data["params"]
        self.assertEqual(params["key"], "test_key_123")
        self.assertTrue(params["txnid"].startswith("TXN-"))
        self.assertEqual(params["amount"], "325.50")
        self.assertEqual(params["firstname"], "Harsh")
        self.assertEqual(params["email"], "harsh@example.com")

        # Verify official SHA-512 hash sequence
        raw = (
            f"test_key_123|{params['txnid']}|325.50|SettleIQ Order|"
            f"Harsh|harsh@example.com|||||||||||test_salt_secret"
        )
        expected_hash = hashlib.sha512(raw.encode("utf-8")).hexdigest().lower()
        self.assertEqual(params["hash"], expected_hash)

        # Ensure merchant salt never appears in response
        self.assertNotIn("test_salt_secret", res.text)

    @patch("app.services.payu_service.settings.PAYU_MERCHANT_SALT", "test_salt_secret")
    @patch("app.services.payu_service.settings.PAYU_MERCHANT_KEY", "test_key_123")
    def test_initiate_nonexistent_payment_returns_404(self) -> None:
        res = self.client.post(
            f"/api/v1/payments/{uuid.uuid4()}/initiate",
            json=self._initiate_payload(),
        )
        self.assertEqual(res.status_code, 404)

    @patch("app.services.payu_service.settings.PAYU_MERCHANT_SALT", "test_salt_secret")
    @patch("app.services.payu_service.settings.PAYU_MERCHANT_KEY", "test_key_123")
    def test_initiate_invalid_payment_state_rejected(self) -> None:
        payment = self._create_payment()
        with TestingSessionLocal() as db:
            db_payment = db.get(Payment, uuid.UUID(payment["id"]))
            assert db_payment is not None
            db_payment.status = "SUCCESS"
            db.commit()

        res = self.client.post(
            f"/api/v1/payments/{payment['id']}/initiate",
            json=self._initiate_payload(),
        )
        self.assertEqual(res.status_code, 400)

    @patch("app.services.payu_service.settings.PAYU_MERCHANT_SALT", "test_salt_secret")
    @patch("app.services.payu_service.settings.PAYU_MERCHANT_KEY", "test_key_123")
    def test_unique_txnid_per_initiation(self) -> None:
        payment = self._create_payment()
        r1 = self.client.post(
            f"/api/v1/payments/{payment['id']}/initiate",
            json=self._initiate_payload(),
        )
        r2 = self.client.post(
            f"/api/v1/payments/{payment['id']}/initiate",
            json=self._initiate_payload(),
        )
        self.assertEqual(r1.status_code, 200)
        self.assertEqual(r2.status_code, 200)
        self.assertNotEqual(
            r1.json()["params"]["txnid"],
            r2.json()["params"]["txnid"],
        )


if __name__ == "__main__":
    unittest.main()
