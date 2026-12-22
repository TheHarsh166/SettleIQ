"""Isolated FastAPI test server launcher and seeder for Stage 3 k6 load testing.

Safety & isolation guarantees:
- Never connects to the production Neon database or reads production data.
- Overrides `app.dependency_overrides[get_db]` with an isolated temporary SQLite file.
- Seeds deterministic synthetic records using `generate_reconciliation_dataset()`.
- Does not call Gemini or any external paid API.
- Cleans up the temporary SQLite database file on exit.
"""

from __future__ import annotations

import argparse
import os
import platform
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

import uvicorn
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

BACKEND_ROOT = Path(__file__).resolve().parents[2]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

import app.models  # noqa: E402, F401
from app.db.base import Base  # noqa: E402
from app.db.session import get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models.exception import Exception as ReconException  # noqa: E402
from app.models.investigation import InvestigationRun  # noqa: E402
from app.models.payment import GatewayTransaction, Payment  # noqa: E402
from app.models.refund import Refund  # noqa: E402
from app.models.settlement import SettlementBatch, SettlementRecord  # noqa: E402
from app.services.reconciliation_service import trigger_reconciliation_run  # noqa: E402
from benchmarks.datasets.synthetic_generators import generate_reconciliation_dataset  # noqa: E402


def create_isolated_sqlite_engine(db_path: Path):
    """Create a SQLite engine configured for multi-request FastAPI/k6 concurrency."""
    engine = create_engine(
        f"sqlite:///{db_path}",
        connect_args={"check_same_thread": False},
    )

    @event.listens_for(engine, "connect")
    def _set_sqlite_pragmas(dbapi_conn, _connection_record):
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA journal_mode=WAL;")
        cursor.execute("PRAGMA busy_timeout=5000;")
        cursor.execute("PRAGMA foreign_keys=ON;")
        cursor.close()

    return engine


def seed_synthetic_database(db: Session, dataset_size: int = 200, seed: int = 42) -> dict[str, int]:
    """Seed deterministic synthetic payments, gateway txns, settlements, exceptions, and investigations."""
    dataset = generate_reconciliation_dataset(size=dataset_size, seed=seed)

    batch = SettlementBatch(
        id=uuid.uuid4(),
        batch_reference=f"K6-BENCH-BATCH-{seed}",
        settlement_date=datetime(2026, 12, 20, tzinfo=timezone.utc).date(),
        status="COMPLETED",
    )
    db.add(batch)
    db.flush()

    db.add_all(
        [
            Payment(
                id=p.id,
                merchant_reference=p.merchant_reference,
                amount=p.amount,
                currency=p.currency,
                status=p.status,
            )
            for p in dataset.inputs.payments
        ]
    )
    db.flush()

    db.add_all(
        [
            GatewayTransaction(
                id=g.id,
                payment_id=g.payment_id,
                merchant_transaction_id=g.merchant_transaction_id,
                payu_transaction_id=g.payu_transaction_id,
                amount=g.amount,
                currency=g.currency,
                status=g.status,
                transaction_time=g.transaction_time,
            )
            for g in dataset.inputs.gateway_transactions
        ]
    )
    db.add_all(
        [
            Refund(
                id=r.id,
                payment_id=r.payment_id,
                gateway_transaction_id=r.gateway_transaction_id,
                merchant_refund_id=f"REF-{r.id}",
                amount=r.amount,
                status=r.status,
            )
            for r in dataset.inputs.refunds
        ]
    )
    db.add_all(
        [
            SettlementRecord(
                id=s.id,
                batch_id=batch.id,
                gateway_transaction_reference=s.gateway_transaction_reference,
                merchant_reference=s.merchant_reference,
                gross_amount=s.gross_amount,
                fee_amount=s.fee_amount,
                tax_amount=s.tax_amount,
                net_amount=s.net_amount,
                currency=s.currency,
                settled_at=s.settled_at,
            )
            for s in dataset.inputs.settlement_records
        ]
    )
    db.commit()

    # Run one initial reconciliation so runs, results, and exceptions exist for read endpoints
    run = trigger_reconciliation_run(db)

    # Seed 2 synthetic InvestigationRun records (no Gemini calls)
    exceptions = db.query(ReconException).limit(2).all()
    inv_count = 0
    for idx, exc in enumerate(exceptions):
        inv = InvestigationRun(
            id=uuid.uuid4(),
            exception_id=exc.id,
            status="COMPLETED" if idx == 0 else "FAILED",
            root_cause="Synthetic benchmark root cause" if idx == 0 else None,
            recommendation="Synthetic benchmark recommendation" if idx == 0 else None,
            confidence=Decimal("0.8500") if idx == 0 else None,
            evidence={"synthetic": True, "benchmark": "k6_stage3"},
            model_name="synthetic-offline",
            input_tokens=120 if idx == 0 else 0,
            output_tokens=60 if idx == 0 else 0,
            duration_ms=42 if idx == 0 else 15,
            structured_report={"summary": "Synthetic benchmark report"} if idx == 0 else None,
            error_message="Synthetic timeout" if idx == 1 else None,
            review_status="PENDING",
            started_at=datetime.now(timezone.utc),
            completed_at=datetime.now(timezone.utc),
        )
        db.add(inv)
        inv_count += 1
    db.commit()

    return {
        "dataset_size": dataset_size,
        "payments": len(dataset.inputs.payments),
        "gateway_transactions": len(dataset.inputs.gateway_transactions),
        "settlement_records": len(dataset.inputs.settlement_records),
        "initial_run_exceptions": db.query(ReconException).count(),
        "seeded_investigations": inv_count,
        "initial_run_id": str(run.id),
    }


def _wait_for_health(base_url: str, timeout_s: float = 15.0) -> None:
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(f"{base_url}/health", timeout=1.0) as resp:
                if resp.status == 200:
                    return
        except Exception:
            time.sleep(0.2)
    raise RuntimeError(f"Test server did not become healthy at {base_url} within {timeout_s}s")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run isolated SettleIQ test server for k6.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8010)
    parser.add_argument("--dataset-size", type=int, default=200)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument(
        "--run-k6",
        action="store_true",
        help="Start server, run k6 load test, save outputs, and shut down cleanly.",
    )
    args = parser.parse_args()

    tmp_dir = Path(tempfile.mkdtemp(prefix="settleiq_k6_"))
    db_path = tmp_dir / "k6_isolated.db"
    engine = create_isolated_sqlite_engine(db_path)
    Base.metadata.create_all(engine)
    TestSessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    def override_get_db():
        db = TestSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    with TestSessionLocal() as seed_db:
        seed_summary = seed_synthetic_database(
            seed_db, dataset_size=args.dataset_size, seed=args.seed
        )

    print(f"Isolated SQLite DB seeded: {db_path}")
    print(f"Seed summary: {seed_summary}")

    base_url = f"http://{args.host}:{args.port}"
    config = uvicorn.Config(app, host=args.host, port=args.port, log_level="warning")
    server = uvicorn.Server(config)

    try:
        if args.run_k6:
            thread = threading.Thread(target=server.run, daemon=True)
            thread.start()
            _wait_for_health(base_url)

            results_dir = BACKEND_ROOT / "benchmarks" / "results"
            results_dir.mkdir(parents=True, exist_ok=True)
            raw_out = results_dir / "k6_raw.json"
            k6_script = BACKEND_ROOT / "benchmarks" / "k6" / "api_load_test.js"

            env = os.environ.copy()
            env["BASE_URL"] = base_url
            env["DATASET_SIZE"] = str(args.dataset_size)
            env["DB_TYPE"] = "sqlite_file_isolated"
            env["MACHINE_INFO"] = f"{platform.system()} {platform.release()} ({platform.machine()})"

            k6_cfg = tmp_dir / "k6_config.json"
            k6_cfg.write_text("{}", encoding="utf-8")

            cmd = [
                "k6",
                "run",
                "--config",
                str(k6_cfg),
                "--out",
                f"json={raw_out}",
                str(k6_script),
            ]
            print(f"Running: {' '.join(cmd)}")
            proc = subprocess.run(cmd, env=env, check=False)

            server.should_exit = True
            thread.join(timeout=5.0)
            sys.exit(proc.returncode)
        else:
            print(f"Starting isolated test server at {base_url} (Ctrl+C to stop)")
            server.run()
    finally:
        app.dependency_overrides.clear()
        engine.dispose()
        for suffix in ("", "-wal", "-shm"):
            p = Path(f"{db_path}{suffix}")
            if p.exists():
                p.unlink(missing_ok=True)
        if tmp_dir.exists():
            try:
                tmp_dir.rmdir()
            except OSError:
                pass


if __name__ == "__main__":
    main()
