import unittest
import uuid
from collections.abc import Generator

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


class TestGatewayTransactionAPI(unittest.TestCase):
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

    def _create_payment(self, amount: str = "499.99", currency: str = "INR") -> dict:
        res = self.client.post(
            "/api/v1/payments",
            json={"amount": amount, "currency": currency},
        )
        self.assertEqual(res.status_code, 201)
        return res.json()

    def test_create_attempt_for_existing_payment(self) -> None:
        payment = self._create_payment(amount="750.00", currency="USD")

        res = self.client.post(f"/api/v1/payments/{payment['id']}/gateway-attempts")
        self.assertEqual(res.status_code, 201)
        data = res.json()
        self.assertEqual(data["payment_id"], payment["id"])
        self.assertEqual(data["amount"], "750.00")
        self.assertEqual(data["currency"], "USD")
        self.assertEqual(data["status"], "PENDING")
        self.assertTrue(data["merchant_transaction_id"].startswith("TXN-"))
        self.assertIsNone(data["payu_transaction_id"])

        # Payment status must remain PENDING
        p_res = self.client.get(f"/api/v1/payments/{payment['id']}")
        self.assertEqual(p_res.json()["status"], "PENDING")

    def test_create_multiple_attempts_with_unique_ids(self) -> None:
        payment = self._create_payment()

        r1 = self.client.post(f"/api/v1/payments/{payment['id']}/gateway-attempts")
        r2 = self.client.post(f"/api/v1/payments/{payment['id']}/gateway-attempts")
        self.assertEqual(r1.status_code, 201)
        self.assertEqual(r2.status_code, 201)
        self.assertNotEqual(r1.json()["id"], r2.json()["id"])
        self.assertNotEqual(
            r1.json()["merchant_transaction_id"],
            r2.json()["merchant_transaction_id"],
        )

    def test_nonexistent_payment_returns_404(self) -> None:
        missing_id = str(uuid.uuid4())
        post_res = self.client.post(f"/api/v1/payments/{missing_id}/gateway-attempts")
        self.assertEqual(post_res.status_code, 404)

        get_res = self.client.get(f"/api/v1/payments/{missing_id}/gateway-attempts")
        self.assertEqual(get_res.status_code, 404)

    def test_list_attempts_filters_by_payment(self) -> None:
        p1 = self._create_payment(amount="100.00")
        p2 = self._create_payment(amount="200.00")

        self.client.post(f"/api/v1/payments/{p1['id']}/gateway-attempts")
        self.client.post(f"/api/v1/payments/{p1['id']}/gateway-attempts")
        self.client.post(f"/api/v1/payments/{p2['id']}/gateway-attempts")

        res1 = self.client.get(f"/api/v1/payments/{p1['id']}/gateway-attempts")
        self.assertEqual(res1.status_code, 200)
        self.assertEqual(len(res1.json()), 2)
        for item in res1.json():
            self.assertEqual(item["payment_id"], p1["id"])

    def test_get_single_attempt_and_404(self) -> None:
        payment = self._create_payment()
        created = self.client.post(
            f"/api/v1/payments/{payment['id']}/gateway-attempts"
        ).json()

        res = self.client.get(f"/api/v1/gateway-attempts/{created['id']}")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["id"], created["id"])

        missing = self.client.get(f"/api/v1/gateway-attempts/{uuid.uuid4()}")
        self.assertEqual(missing.status_code, 404)

    def test_client_cannot_set_gateway_status(self) -> None:
        payment = self._create_payment()
        res = self.client.post(
            f"/api/v1/payments/{payment['id']}/gateway-attempts",
            json={"status": "SUCCESS"},
        )
        self.assertEqual(res.status_code, 422)


if __name__ == "__main__":
    unittest.main()
