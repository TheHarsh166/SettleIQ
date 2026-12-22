import argparse
import json
import sys
import time
import tracemalloc
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

BACKEND_ROOT = Path(__file__).resolve().parents[2]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.services.reconciliation_engine import reconcile_records  # noqa: E402
from benchmarks.datasets.synthetic_generators import (  # noqa: E402
    OutcomeKey,
    generate_reconciliation_dataset,
)

CATEGORIES = (
    "MATCHED",
    "MISMATCHED",
    "MISSING_GATEWAY",
    "MISSING_SETTLEMENT",
    "UNKNOWN_GATEWAY",
    "UNKNOWN_SETTLEMENT",
    "DUPLICATE",
)


def compute_classification_metrics(
    expected_by_key: dict[OutcomeKey, str],
    actual_by_key: dict[OutcomeKey, str],
) -> tuple[float, dict[str, dict[str, float | int]]]:
    """Compute overall accuracy and per-category precision/recall over complete outcome keys."""
    all_keys = set(expected_by_key.keys()) | set(actual_by_key.keys())
    correct = sum(
        1 for k in all_keys if expected_by_key.get(k) == actual_by_key.get(k)
    )
    overall_accuracy = (correct / len(expected_by_key)) if expected_by_key else 0.0

    tp: Counter[str] = Counter()
    fp: Counter[str] = Counter()
    fn: Counter[str] = Counter()

    for k in all_keys:
        exp_cat = expected_by_key.get(k)
        act_cat = actual_by_key.get(k)
        if exp_cat == act_cat and exp_cat is not None:
            tp[exp_cat] += 1
        else:
            if act_cat is not None:
                fp[act_cat] += 1
            if exp_cat is not None:
                fn[exp_cat] += 1

    per_category: dict[str, dict[str, float | int]] = {}
    for cat in CATEGORIES:
        cat_tp = tp[cat]
        cat_fp = fp[cat]
        cat_fn = fn[cat]
        precision = (cat_tp / (cat_tp + cat_fp)) if (cat_tp + cat_fp) > 0 else 0.0
        recall = (cat_tp / (cat_tp + cat_fn)) if (cat_tp + cat_fn) > 0 else 0.0
        per_category[cat] = {
            "tp": cat_tp,
            "fp": cat_fp,
            "fn": cat_fn,
            "precision": round(precision, 6),
            "recall": round(recall, 6),
        }

    return round(overall_accuracy, 6), per_category


def run_reconciliation_benchmark(
    sizes: tuple[int, ...] = (100, 1000, 5000, 10000),
    repetitions: int = 5,
    seed: int = 42,
) -> dict[str, Any]:
    """Execute reconciliation engine benchmarks across dataset sizes."""
    runs: list[dict[str, Any]] = []

    for sz in sizes:
        dataset = generate_reconciliation_dataset(size=sz, seed=seed)
        durations_ms: list[float] = []
        peak_kb_values: list[float] = []
        last_outcomes = []

        for _ in range(repetitions):
            tracemalloc.start()
            t0 = time.perf_counter()
            outcomes = reconcile_records(
                payments=dataset.inputs.payments,
                gateway_transactions=dataset.inputs.gateway_transactions,
                settlement_records=dataset.inputs.settlement_records,
                refunds=dataset.inputs.refunds,
            )
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            _, peak_bytes = tracemalloc.get_traced_memory()
            tracemalloc.stop()

            durations_ms.append(elapsed_ms)
            peak_kb_values.append(peak_bytes / 1024.0)
            last_outcomes = outcomes

        actual_by_key: dict[OutcomeKey, str] = {
            (o.payment_id, o.gateway_transaction_id, o.settlement_record_id): o.result_status
            for o in last_outcomes
        }
        accuracy, per_category = compute_classification_metrics(
            dataset.ground_truth.expected_by_key,
            actual_by_key,
        )

        avg_ms = sum(durations_ms) / len(durations_ms)
        throughput = (
            len(last_outcomes) / (avg_ms / 1000.0) if avg_ms > 0 else 0.0
        )

        runs.append(
            {
                "input_scenario_size": sz,
                "expected_outcome_count": len(dataset.ground_truth.expected_by_key),
                "actual_outcome_count": len(last_outcomes),
                "repetitions": repetitions,
                "avg_duration_ms": round(avg_ms, 3),
                "min_duration_ms": round(min(durations_ms), 3),
                "max_duration_ms": round(max(durations_ms), 3),
                "throughput_outcomes_per_sec": round(throughput, 2),
                "avg_peak_memory_kb": round(sum(peak_kb_values) / len(peak_kb_values), 2),
                "overall_accuracy": accuracy,
                "per_category_metrics": per_category,
                "scenario_counts": dataset.ground_truth.scenario_counts,
            }
        )

    return {
        "benchmark": "reconciliation_engine",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "seed": seed,
        "repetitions": repetitions,
        "results": runs,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Benchmark SettleIQ reconciliation engine.")
    parser.add_argument("--repetitions", type=int, default=5)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    report = run_reconciliation_benchmark(repetitions=args.repetitions, seed=args.seed)

    results_dir = BACKEND_ROOT / "benchmarks" / "results"
    results_dir.mkdir(parents=True, exist_ok=True)
    out_path = results_dir / "reconciliation_benchmark.json"
    out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    print(f"Reconciliation Benchmark (repetitions={report['repetitions']}, seed={report['seed']})")
    for row in report["results"]:
        print(
            f"  size={row['input_scenario_size']:5d} | "
            f"expected={row['expected_outcome_count']:5d} | "
            f"actual={row['actual_outcome_count']:5d} | "
            f"acc={row['overall_accuracy']:.4f} | "
            f"avg={row['avg_duration_ms']:7.3f} ms | "
            f"tput={row['throughput_outcomes_per_sec']:10.1f} outcomes/s | "
            f"peak_mem={row['avg_peak_memory_kb']:8.1f} KB"
        )
    print(f"Saved: {out_path}")


if __name__ == "__main__":
    main()
