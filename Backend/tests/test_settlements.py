import unittest
import uuid
from collections.abc import Generator

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.session import get_db
from app.main import app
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


HEADER = "gateway_transaction_reference,merchant_reference,gross_amount,fee_amount,tax_amount,net_amount,currency,settled_at\n"


class TestSettlementAPI(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        SettlementBatch.__table__.create(bind=test_engine)
        SettlementRecord.__table__.create(bind=test_engine)
        app.dependency_overrides[get_db] = override_get_db
        cls.client = TestClient(app)

    @classmethod
    def tearDownClass(cls) -> None:
        app.dependency_overrides.clear()
        SettlementRecord.__table__.drop(bind=test_engine)
        SettlementBatch.__table__.drop(bind=test_engine)
        test_engine.dispose()

    def setUp(self) -> None:
        with TestingSessionLocal() as db:
            db.query(SettlementRecord).delete()
            db.query(SettlementBatch).delete()
            db.commit()

    def _upload(self, content: bytes, filename: str = "settlement.csv"):
        return self.client.post(
            "/api/v1/settlements/upload",
            files={"file": (filename, content, "text/csv")},
        )

    def test_valid_csv_upload_and_duplicate_refs_preserved(self) -> None:
        csv_data = (
            HEADER
            + "MIH-UNKNOWN-1,PAY-1,1000.00,20.00,3.60,976.40,INR,2026-12-18T10:15:00Z\n"
            + "MIH-UNKNOWN-1,PAY-1,1000.00,20.00,3.60,976.40,INR,2026-12-18T10:15:00Z\n"
        ).encode("utf-8")

        res = self._upload(csv_data)
        self.assertEqual(res.status_code, 201)
        data = res.json()
        self.assertEqual(data["batch"]["status"], "COMPLETED")
        self.assertEqual(data["batch"]["total_rows"], 2)
        self.assertEqual(data["batch"]["valid_rows"], 2)
        self.assertEqual(data["batch"]["invalid_rows"], 0)
        self.assertEqual(data["errors"], [])

        # Duplicate file upload is rejected with 409
        dup = self._upload(csv_data, filename="renamed.csv")
        self.assertEqual(dup.status_code, 409)

    def test_empty_and_malformed_files_rejected(self) -> None:
        self.assertEqual(self._upload(b"").status_code, 400)
        self.assertEqual(self._upload(b"\xff\xfe\x00\x00").status_code, 400)
        self.assertEqual(
            self._upload(b"col_a,col_b\n1,2\n").status_code,
            400,
        )

    def test_partial_import_with_invalid_rows(self) -> None:
        csv_data = (
            HEADER
            + "MIH-1,PAY-1,500.00,10.00,1.80,488.20,INR,2026-12-18T10:00:00Z\n"
            + "MIH-2,PAY-2,-10.00,0.00,0.00,-10.00,INR,2026-12-18T10:00:00Z\n"
            + "MIH-3,PAY-3,100.00,0.00,0.00,100.00,inr,2026-12-18T10:00:00Z\n"
            + "MIH-4,PAY-4,100.00,0.00,0.00,100.00,INR,not-a-date\n"
        ).encode("utf-8")

        res = self._upload(csv_data)
        self.assertEqual(res.status_code, 201)
        data = res.json()
        self.assertEqual(data["batch"]["status"], "COMPLETED")
        self.assertEqual(data["batch"]["total_rows"], 4)
        self.assertEqual(data["batch"]["valid_rows"], 1)
        self.assertEqual(data["batch"]["invalid_rows"], 3)
        self.assertEqual(len(data["errors"]), 3)

    def test_batches_and_records_pagination_and_404(self) -> None:
        csv_data = (
            HEADER
            + "MIH-1,PAY-1,100.00,0.00,0.00,100.00,INR,2026-12-18T10:00:00Z\n"
            + "MIH-2,PAY-2,200.00,0.00,0.00,200.00,INR,2026-12-18T10:01:00Z\n"
            + "MIH-3,PAY-3,300.00,0.00,0.00,300.00,INR,2026-12-18T10:02:00Z\n"
        ).encode("utf-8")
        batch_id = self._upload(csv_data).json()["batch"]["id"]

        batches = self.client.get("/api/v1/settlements/batches?offset=0&limit=10")
        self.assertEqual(batches.status_code, 200)
        self.assertEqual(len(batches.json()), 1)

        batch = self.client.get(f"/api/v1/settlements/batches/{batch_id}")
        self.assertEqual(batch.status_code, 200)

        records = self.client.get(
            f"/api/v1/settlements/batches/{batch_id}/records?offset=1&limit=2"
        )
        self.assertEqual(records.status_code, 200)
        self.assertEqual(len(records.json()), 2)

        self.assertEqual(
            self.client.get(f"/api/v1/settlements/batches/{uuid.uuid4()}").status_code,
            404,
        )


if __name__ == "__main__":
    unittest.main()
