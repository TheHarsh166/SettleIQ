import argparse
import json
import sys
import time
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

BACKEND_ROOT = Path(__file__).resolve().parents[2]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.models.exception import Exception as ReconException  # noqa: E402
from app.models.exception import ExceptionHistory, ExceptionOccurrence  # noqa: E402
from app.models.payment import GatewayTransaction, Payment  # noqa: E402
from app.models.reconciliation import ReconciliationResult, ReconciliationRun  # noqa: E402
from app.models.refund import Refund  # noqa: E402
from app.models.settlement import SettlementBatch, SettlementRecord  # noqa: E402
from app.services.exception_service import (  # noqa: E402
    classify_severity,
    compute_fingerprint,
    process_reconciliation_exceptions,
)
from app.services.reconciliation_engine import reconcile_records  # noqa: E402
from benchmarks.datasets.synthetic_generators import generate_reconciliation_dataset  # noqa: E402

ISOLATED_TABLES = [
    Payment.__table__,
    GatewayTransaction.__table__,
    Refund.__table__,
    SettlementBatch.__table__,
    SettlementRecord.__table__,
    ReconciliationRun.__table__,
    ReconciliationResult.__table__,
    ReconException.__table__,
    ExceptionOccurrence.__table__,
    ExceptionHistory.__table__,
]


def _create_isolated_session() -> tuple[Any, Session]:
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    for tbl in ISOLATED_TABLES:
        tbl.create(bind=engine)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    return engine, SessionLocal()


def evaluate_severity_boundaries() -> dict[str, Any]:
    """Evaluate classify_severity against documented boundary thresholds."""
    cases = [
        # (result_status, expected_amount, actual_amount, expected_severity)
        ("MISMATCHED", Decimal("9999.99"), Decimal("9900.00"), "MEDIUM"),
        ("MISMATCHED", Decimal("10000.00"), Decimal("9900.00"), "HIGH"),
        ("MISMATCHED", Decimal("49999.99"), Decimal("49000.00"), "HIGH"),
        ("MISMATCHED", Decimal("50000.00"), Decimal("49000.00"), "CRITICAL"),
        ("MISMATCHED", Decimal("50000.01"), Decimal("49000.00"), "CRITICAL"),
        ("DUPLICATE", Decimal("9999.99"), Decimal("9999.99"), "MEDIUM"),
        ("DUPLICATE", Decimal("10000.00"), Decimal("10000.00"), "HIGH"),
        ("DUPLICATE", Decimal("49999.99"), Decimal("49999.99"), "HIGH"),
        ("DUPLICATE", Decimal("50000.00"), Decimal("50000.00"), "CRITICAL"),
        ("DUPLICATE", Decimal("50000.01"), Decimal("50000.01"), "CRITICAL"),
        ("MISSING_GATEWAY", Decimal("9999.99"), None, "MEDIUM"),
        ("MISSING_GATEWAY", Decimal("10000.00"), None, "HIGH"),
        ("MISSING_GATEWAY", Decimal("50000.00"), None, "HIGH"),
        ("MISSING_SETTLEMENT", Decimal("9999.99"), None, "LOW"),
        ("MISSING_SETTLEMENT", Decimal("10000.00"), None, "MEDIUM"),
        ("MISSING_SETTLEMENT", Decimal("50000.00"), None, "MEDIUM"),
    ]

    details = []
    passed = 0
    for status, exp_amt, act_amt, expected_sev in cases:
        actual_sev = classify_severity(status, exp_amt, act_amt)
        ok = actual_sev == expected_sev
        if ok:
            passed += 1
        details.append(
            {
                "result_status": status,
                "expected_amount": str(exp_amt),
                "actual_amount": str(act_amt) if act_amt is not None else None,
                "expected_severity": expected_sev,
                "actual_severity": actual_sev,
                "passed": ok,
            }
        )

    return {
        "total_cases": len(cases),
        "passed": passed,
        "accuracy": round(passed / len(cases), 6),
        "cases": details,
    }


def evaluate_fingerprints() -> dict[str, Any]:
    """Verify fingerprint stability for identical inputs and distinction for different inputs."""
    p_id = uuid.uuid4()
    g_id = uuid.uuid4()
    s_id = uuid.uuid4()
    run_id = uuid.uuid4()

    r1 = ReconciliationResult(
        run_id=run_id,
        payment_id=p_id,
        gateway_transaction_id=g_id,
        settlement_record_id=s_id,
        result_status="MISMATCHED",
    )
    r2 = ReconciliationResult(
        run_id=uuid.uuid4(),  # different run_id, same discrepancy identity
        payment_id=p_id,
        gateway_transaction_id=g_id,
        settlement_record_id=s_id,
        result_status="MISMATCHED",
    )
    r3 = ReconciliationResult(
        run_id=run_id,
        payment_id=p_id,
        gateway_transaction_id=g_id,
        settlement_record_id=s_id,
        result_status="DUPLICATE",  # different status
    )
    r4 = ReconciliationResult(
        run_id=run_id,
        payment_id=uuid.uuid4(),  # different payment_id
        gateway_transaction_id=g_id,
        settlement_record_id=s_id,
        result_status="MISMATCHED",
    )

    fp1 = compute_fingerprint(r1)
    fp2 = compute_fingerprint(r2)
    fp3 = compute_fingerprint(r3)
    fp4 = compute_fingerprint(r4)

    stable = fp1 == fp2
    distinct = len({fp1, fp3, fp4}) == 3

    return {
        "stability_passed": stable,
        "distinction_passed": distinct,
        "sample_fingerprint_length": len(fp1),
    }


def run_exception_benchmark(
    dataset_size: int = 1000,
    repetitions: int = 3,
    seed: int = 42,
) -> dict[str, Any]:
    """Benchmark exception processing, deduplication, occurrences, and audit history."""
    severity_eval = evaluate_severity_boundaries()
    fingerprint_eval = evaluate_fingerprints()

    dataset = generate_reconciliation_dataset(size=dataset_size, seed=seed)
    outcomes = reconcile_records(
        payments=dataset.inputs.payments,
        gateway_transactions=dataset.inputs.gateway_transactions,
        settlement_records=dataset.inputs.settlement_records,
        refunds=dataset.inputs.refunds,
    )
    non_matched = [o for o in outcomes if o.result_status != "MATCHED"]

    run1_times_ms: list[float] = []
    run2_times_ms: list[float] = []
    last_dedup_snapshot: dict[str, Any] = {}

    for _ in range(repetitions):
        engine, db = _create_isolated_session()
        try:
            # Seed referenced payments, gateway txns, and settlement records
            batch = SettlementBatch(
                id=uuid.uuid4(),
                batch_reference="BENCH-BATCH-1",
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

            # Run 1
            run1 = ReconciliationRun(status="COMPLETED")
            db.add(run1)
            db.flush()
            db.add_all(
                [
                    ReconciliationResult(
                        run_id=run1.id,
                        payment_id=o.payment_id,
                        gateway_transaction_id=o.gateway_transaction_id,
                        settlement_record_id=o.settlement_record_id,
                        result_status=o.result_status,
                        expected_amount=o.expected_amount,
                        actual_amount=o.actual_amount,
                        evidence=o.evidence,
                    )
                    for o in non_matched
                ]
            )
            db.commit()

            t0 = time.perf_counter()
            created_run1 = process_reconciliation_exceptions(db, run1.id)
            db.commit()
            run1_times_ms.append((time.perf_counter() - t0) * 1000.0)

            exc_after_run1 = db.scalar(select(func.count(ReconException.id))) or 0
            occ_after_run1 = db.scalar(select(func.count(ExceptionOccurrence.id))) or 0
            hist_after_run1 = db.scalar(select(func.count(ExceptionHistory.id))) or 0

            # Run 2 with identical discrepancy identities (deduplication test)
            run2 = ReconciliationRun(status="COMPLETED")
            db.add(run2)
            db.flush()
            db.add_all(
                [
                    ReconciliationResult(
                        run_id=run2.id,
                        payment_id=o.payment_id,
                        gateway_transaction_id=o.gateway_transaction_id,
                        settlement_record_id=o.settlement_record_id,
                        result_status=o.result_status,
                        expected_amount=o.expected_amount,
                        actual_amount=o.actual_amount,
                        evidence=o.evidence,
                    )
                    for o in non_matched
                ]
            )
            db.commit()

            t1 = time.perf_counter()
            created_run2 = process_reconciliation_exceptions(db, run2.id)
            db.commit()
            run2_times_ms.append((time.perf_counter() - t1) * 1000.0)

            exc_after_run2 = db.scalar(select(func.count(ReconException.id))) or 0
            occ_after_run2 = db.scalar(select(func.count(ExceptionOccurrence.id))) or 0
            hist_after_run2 = db.scalar(select(func.count(ExceptionHistory.id))) or 0

            last_dedup_snapshot = {
                "non_matched_results_per_run": len(non_matched),
                "run1_created_exceptions": created_run1,
                "run2_created_exceptions": created_run2,
                "exceptions_after_run1": exc_after_run1,
                "exceptions_after_run2": exc_after_run2,
                "deduplication_zero_new_exceptions_on_run2": created_run2 == 0 and exc_after_run1 == exc_after_run2,
                "occurrences_after_run1": occ_after_run1,
                "occurrences_after_run2": occ_after_run2,
                "occurrences_correctly_linked": occ_after_run2 == occ_after_run1 + len(non_matched),
                "history_entries_after_run1": hist_after_run1,
                "history_entries_after_run2": hist_after_run2,
                "audit_history_complete": hist_after_run1 == exc_after_run1 and hist_after_run2 == exc_after_run1,
            }
        finally:
            db.close()
            engine.dispose()

    avg_r1_ms = sum(run1_times_ms) / len(run1_times_ms)
    avg_r2_ms = sum(run2_times_ms) / len(run2_times_ms)
    tput_r1 = len(non_matched) / (avg_r1_ms / 1000.0) if avg_r1_ms > 0 else 0.0
    tput_r2 = len(non_matched) / (avg_r2_ms / 1000.0) if avg_r2_ms > 0 else 0.0

    return {
        "benchmark": "exception_detection",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "database": "sqlite:///:memory: (isolated)",
        "dataset_size": dataset_size,
        "repetitions": repetitions,
        "seed": seed,
        "severity_boundary_eval": severity_eval,
        "fingerprint_eval": fingerprint_eval,
        "deduplication_and_audit": last_dedup_snapshot,
        "performance": {
            "run1_avg_ms": round(avg_r1_ms, 3),
            "run1_throughput_exceptions_per_sec": round(tput_r1, 2),
            "run2_dedup_avg_ms": round(avg_r2_ms, 3),
            "run2_throughput_exceptions_per_sec": round(tput_r2, 2),
        },
        "skipped_tests": [],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Benchmark SettleIQ exception detection.")
    parser.add_argument("--size", type=int, default=1000)
    parser.add_argument("--repetitions", type=int, default=3)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    report = run_exception_benchmark(
        dataset_size=args.size,
        repetitions=args.repetitions,
        seed=args.seed,
    )

    results_dir = BACKEND_ROOT / "benchmarks" / "results"
    results_dir.mkdir(parents=True, exist_ok=True)
    out_path = results_dir / "exceptions_benchmark.json"
    out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    sev = report["severity_boundary_eval"]
    fp = report["fingerprint_eval"]
    dedup = report["deduplication_and_audit"]
    perf = report["performance"]

    print(f"Exception Benchmark (size={report['dataset_size']}, repetitions={report['repetitions']})")
    print(f"  Severity boundaries: {sev['passed']}/{sev['total_cases']} passed (acc={sev['accuracy']:.4f})")
    print(f"  Fingerprints: stability={fp['stability_passed']}, distinction={fp['distinction_passed']}")
    print(
        f"  Deduplication: run1_created={dedup['run1_created_exceptions']}, "
        f"run2_created={dedup['run2_created_exceptions']}, "
        f"occ={dedup['occurrences_after_run1']}->{dedup['occurrences_after_run2']}, "
        f"audit_complete={dedup['audit_history_complete']}"
    )
    print(
        f"  Performance: run1={perf['run1_avg_ms']:.2f} ms ({perf['run1_throughput_exceptions_per_sec']:.1f} exc/s), "
        f"run2_dedup={perf['run2_dedup_avg_ms']:.2f} ms ({perf['run2_throughput_exceptions_per_sec']:.1f} exc/s)"
    )
    print(f"Saved: {out_path}")


if __name__ == "__main__":
    main()
