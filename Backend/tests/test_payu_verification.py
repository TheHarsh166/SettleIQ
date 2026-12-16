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


def build_reverse_hash(
    *,
    status: str,
    txnid: str,
    amount: str,
    productinfo: str = "SettleIQ Order",
    firstname: str = "Harsh",
    email: str = "harsh@example.com",
    key: str = TEST_KEY,
    salt: str = TEST_SALT,
) -> str:
    raw = (
        f"{salt}|{status}|||||||||||"
        f"{email}|{firstname}|{productinfo}|{amount}|{txnid}|{key}"
    )
    return hashlib.sha512(raw.encode("utf-8")).hexdigest().lower()


class TestPayUVerificationAPI(unittest.TestCase):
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

    def _create_and_initiate(self, amount: str = "450.00") -> tuple[str, str, str]:
        p_res = self.client.post("/api/v1/payments", json={"amount": amount})
        self.assertEqual(p_res.status_code, 201)
        payment_id = p_res.json()["id"]

        init_res = self.client.post(
            f"/api/v1/payments/{payment_id}/initiate",
            json={
                "firstname": "Harsh",
                "email": "harsh@example.com",
                "phone": "9876543210",
                "productinfo": "SettleIQ Order",
            },
        )
        self.assertEqual(init_res.status_code, 200)
        data = init_res.json()
        return payment_id, data["attempt_id"], data["params"]["txnid"]

    def _form_payload(
        self,
        *,
        txnid: str,
        amount: str = "450.00",
        status: str = "success",
        mihpayid: str = "MIH123456",
        hash_override: str | None = None,
    ) -> dict[str, str]:
        computed_hash = (
            hash_override
            if hash_override is not None
            else build_reverse_hash(status=status, txnid=txnid, amount=amount)
        )
        payload = {
            "key": TEST_KEY,
            "txnid": txnid,
            "amount": amount,
            "productinfo": "SettleIQ Order",
            "firstname": "Harsh",
            "email": "harsh@example.com",
            "status": status,
            "mihpayid": mihpayid,
        }
        if computed_hash != "":
            payload["hash"] = computed_hash
        return payload

    @patch("app.services.payu_verification_service.settings.PAYU_MERCHANT_SALT", TEST_SALT)
    @patch("app.services.payu_verification_service.settings.PAYU_MERCHANT_KEY", TEST_KEY)
    @patch("app.services.payu_service.settings.PAYU_MERCHANT_SALT", TEST_SALT)
    @patch("app.services.payu_service.settings.PAYU_MERCHANT_KEY", TEST_KEY)
    def test_valid_success_callback(self) -> None:
        payment_id, attempt_id, txnid = self._create_and_initiate()
        res = self.client.post(
            "/api/v1/payments/payu/success",
            data=self._form_payload(txnid=txnid, status="success"),
        )
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["status"], "SUCCESS")

        p_res = self.client.get(f"/api/v1/payments/{payment_id}")
        self.assertEqual(p_res.json()["status"], "SUCCESS")
        a_res = self.client.get(f"/api/v1/gateway-attempts/{attempt_id}")
        self.assertEqual(a_res.json()["status"], "SUCCESS")
        self.assertEqual(a_res.json()["payu_transaction_id"], "MIH123456")

    @patch("app.services.payu_verification_service.settings.PAYU_MERCHANT_SALT", TEST_SALT)
    @patch("app.services.payu_verification_service.settings.PAYU_MERCHANT_KEY", TEST_KEY)
    @patch("app.services.payu_service.settings.PAYU_MERCHANT_SALT", TEST_SALT)
    @patch("app.services.payu_service.settings.PAYU_MERCHANT_KEY", TEST_KEY)
    def test_valid_failure_callback(self) -> None:
        payment_id, attempt_id, txnid = self._create_and_initiate()
        res = self.client.post(
            "/api/v1/payments/payu/failure",
            data=self._form_payload(txnid=txnid, status="failure"),
        )
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["status"], "FAILED")
        self.assertEqual(
            self.client.get(f"/api/v1/payments/{payment_id}").json()["status"],
            "FAILED",
        )
        self.assertEqual(
            self.client.get(f"/api/v1/gateway-attempts/{attempt_id}").json()["status"],
            "FAILED",
        )

    @patch("app.services.payu_verification_service.settings.PAYU_MERCHANT_SALT", TEST_SALT)
    @patch("app.services.payu_verification_service.settings.PAYU_MERCHANT_KEY", TEST_KEY)
    @patch("app.services.payu_service.settings.PAYU_MERCHANT_SALT", TEST_SALT)
    @patch("app.services.payu_service.settings.PAYU_MERCHANT_KEY", TEST_KEY)
    def test_invalid_and_missing_hash_rejected(self) -> None:
        payment_id, _, txnid = self._create_and_initiate()
        bad = self.client.post(
            "/api/v1/payments/payu/success",
            data=self._form_payload(txnid=txnid, hash_override="deadbeef"),
        )
        self.assertEqual(bad.status_code, 400)

        missing = self.client.post(
            "/api/v1/payments/payu/success",
            data=self._form_payload(txnid=txnid, hash_override=""),
        )
        self.assertEqual(missing.status_code, 400)
        self.assertEqual(
            self.client.get(f"/api/v1/payments/{payment_id}").json()["status"],
            "PENDING",
        )

    @patch("app.services.payu_verification_service.settings.PAYU_MERCHANT_SALT", TEST_SALT)
    @patch("app.services.payu_verification_service.settings.PAYU_MERCHANT_KEY", TEST_KEY)
    @patch("app.services.payu_service.settings.PAYU_MERCHANT_SALT", TEST_SALT)
    @patch("app.services.payu_service.settings.PAYU_MERCHANT_KEY", TEST_KEY)
    def test_incorrect_amount_and_unknown_txnid(self) -> None:
        payment_id, _, txnid = self._create_and_initiate(amount="450.00")
        bad_amt = self.client.post(
            "/api/v1/payments/payu/success",
            data=self._form_payload(txnid=txnid, amount="1.00"),
        )
        self.assertEqual(bad_amt.status_code, 400)
        self.assertEqual(
            self.client.get(f"/api/v1/payments/{payment_id}").json()["status"],
            "PENDING",
        )

        unknown = self.client.post(
            "/api/v1/payments/payu/success",
            data=self._form_payload(txnid="TXN-UNKNOWN-999"),
        )
        self.assertEqual(unknown.status_code, 404)

    @patch("app.services.payu_verification_service.settings.PAYU_MERCHANT_SALT", TEST_SALT)
    @patch("app.services.payu_verification_service.settings.PAYU_MERCHANT_KEY", TEST_KEY)
    @patch("app.services.payu_service.settings.PAYU_MERCHANT_SALT", TEST_SALT)
    @patch("app.services.payu_service.settings.PAYU_MERCHANT_KEY", TEST_KEY)
    def test_idempotent_callback_and_webhook(self) -> None:
        _, _, txnid = self._create_and_initiate()
        payload = self._form_payload(txnid=txnid, status="success")

        r1 = self.client.post("/api/v1/payments/payu/success", data=payload)
        self.assertEqual(r1.status_code, 200)
        self.assertEqual(r1.json()["idempotent"], "false")

        r2 = self.client.post("/api/v1/payments/payu/success", data=payload)
        self.assertEqual(r2.status_code, 200)
        self.assertEqual(r2.json()["idempotent"], "true")

        w1 = self.client.post("/api/v1/payments/payu/webhook", data=payload)
        self.assertEqual(w1.status_code, 200)
        self.assertEqual(w1.json()["idempotent"], "true")

        # Conflicting failure after success is rejected
        conflict = self.client.post(
            "/api/v1/payments/payu/webhook",
            data=self._form_payload(txnid=txnid, status="failure"),
        )
        self.assertEqual(conflict.status_code, 409)

    @patch("app.services.payu_verification_service.settings.PAYU_MERCHANT_SALT", TEST_SALT)
    @patch("app.services.payu_verification_service.settings.PAYU_MERCHANT_KEY", TEST_KEY)
    @patch("app.services.payu_service.settings.PAYU_MERCHANT_SALT", TEST_SALT)
    @patch("app.services.payu_service.settings.PAYU_MERCHANT_KEY", TEST_KEY)
    def test_pending_response_keeps_pending(self) -> None:
        payment_id, _, txnid = self._create_and_initiate()
        res = self.client.post(
            "/api/v1/payments/payu/webhook",
            data=self._form_payload(txnid=txnid, status="pending"),
        )
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["status"], "PENDING")
        self.assertEqual(
            self.client.get(f"/api/v1/payments/{payment_id}").json()["status"],
            "PENDING",
        )


if __name__ == "__main__":
    unittest.main()
