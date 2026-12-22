from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
from app.db.session import get_db
from app.main import app
from benchmarks.k6.run_test_server import (
    create_isolated_sqlite_engine,
    seed_synthetic_database,
)


def test_isolated_k6_server_seed_and_endpoints(tmp_path: Path):
    db_path = tmp_path / "test_k6.db"
    engine = create_isolated_sqlite_engine(db_path)
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    with SessionLocal() as db:
        summary = seed_synthetic_database(db, dataset_size=30, seed=42)
        assert summary["payments"] > 0
        assert summary["initial_run_exceptions"] > 0
        assert summary["seeded_investigations"] == 2

    def override_db():
        db = SessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_db
    try:
        client = TestClient(app)

        assert client.get("/health").status_code == 200
        assert client.get("/api/v1/analytics/overview").status_code == 200
        assert len(client.get("/api/v1/payments?offset=0&limit=20").json()) == 20
        assert len(client.get("/api/v1/exceptions?offset=0&limit=20").json()) > 0
        inv_resp = client.get("/api/v1/investigations?offset=0&limit=20")
        assert inv_resp.status_code == 200
        assert inv_resp.json()["total"] == 2

        recon_resp = client.post("/api/v1/reconciliation/runs")
        assert recon_resp.status_code == 201
    finally:
        app.dependency_overrides.clear()
        engine.dispose()
