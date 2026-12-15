import unittest
import uuid
from collections.abc import Generator

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.session import get_db
from app.main import app
from app.models.payment import Payment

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


class TestPaymentAPI(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        Payment.__table__.create(bind=test_engine)
        app.dependency_overrides[get_db] = override_get_db
        cls.client = TestClient(app)

    @classmethod
    def tearDownClass(cls) -> None:
        app.dependency_overrides.clear()
        Payment.__table__.drop(bind=test_engine)
        test_engine.dispose()

    def setUp(self) -> None:
        with TestingSessionLocal() as db:
            db.query(Payment).delete()
            db.commit()

    def test_01_02_03_create_valid_payment(self) -> None:
        res = self.client.post("/api/v1/payments", json={"amount": "250.50"})
        self.assertEqual(res.status_code, 201)
        data = res.json()
        self.assertEqual(data["amount"], "250.50")
        self.assertEqual(data["currency"], "INR")
        self.assertEqual(data["status"], "PENDING")
        self.assertTrue(data["merchant_reference"].startswith("PAY-"))
        self.assertIn("id", data)
        self.assertIn("created_at", data)
        self.assertIn("updated_at", data)

    def test_04_reject_zero_and_negative_amounts(self) -> None:
        for bad_amount in ("0", "0.00", "-10.00"):
            res = self.client.post("/api/v1/payments", json={"amount": bad_amount})
            self.assertEqual(res.status_code, 422)

    def test_05_reject_invalid_currencies(self) -> None:
        for bad_currency in ("inr", "IN", "INRX", "12A"):
            res = self.client.post(
                "/api/v1/payments",
                json={"amount": "100.00", "currency": bad_currency},
            )
            self.assertEqual(res.status_code, 422)

    def test_06_07_list_and_paginate_payments(self) -> None:
        created_ids = []
        for i in range(5):
            res = self.client.post(
                "/api/v1/payments",
                json={"amount": f"{100 + i}.00"},
            )
            self.assertEqual(res.status_code, 201)
            created_ids.append(res.json()["id"])

        list_res = self.client.get("/api/v1/payments")
        self.assertEqual(list_res.status_code, 200)
        self.assertEqual(len(list_res.json()), 5)

        page_res = self.client.get("/api/v1/payments?offset=1&limit=2")
        self.assertEqual(page_res.status_code, 200)
        self.assertEqual(len(page_res.json()), 2)

        bad_limit = self.client.get("/api/v1/payments?limit=101")
        self.assertEqual(bad_limit.status_code, 422)

    def test_08_get_payment_by_id(self) -> None:
        create_res = self.client.post("/api/v1/payments", json={"amount": "500.00"})
        payment_id = create_res.json()["id"]

        get_res = self.client.get(f"/api/v1/payments/{payment_id}")
        self.assertEqual(get_res.status_code, 200)
        self.assertEqual(get_res.json()["id"], payment_id)

    def test_09_get_nonexistent_payment_returns_404(self) -> None:
        random_id = str(uuid.uuid4())
        res = self.client.get(f"/api/v1/payments/{random_id}")
        self.assertEqual(res.status_code, 404)

    def test_10_reject_client_setting_status(self) -> None:
        res = self.client.post(
            "/api/v1/payments",
            json={"amount": "100.00", "status": "SUCCESS"},
        )
        self.assertEqual(res.status_code, 422)


if __name__ == "__main__":
    unittest.main()
