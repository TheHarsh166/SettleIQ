from benchmarks.scripts.bench_exceptions import (
    evaluate_fingerprints,
    evaluate_severity_boundaries,
    run_exception_benchmark,
)
from benchmarks.scripts.bench_reconciliation import (
    CATEGORIES,
    compute_classification_metrics,
    run_reconciliation_benchmark,
)


def test_compute_classification_metrics_handles_perfect_and_zero_division():
    expected = {
        ("p1", "g1", "s1"): "MATCHED",
        ("p2", "g2", "s2"): "MISMATCHED",
    }
    actual = {
        ("p1", "g1", "s1"): "MATCHED",
        ("p2", "g2", "s2"): "MISMATCHED",
    }
    accuracy, per_category = compute_classification_metrics(expected, actual)
    assert accuracy == 1.0
    assert per_category["MATCHED"]["precision"] == 1.0
    assert per_category["MATCHED"]["recall"] == 1.0
    # Category with zero expected and zero actual should not raise ZeroDivisionError
    assert per_category["DUPLICATE"]["precision"] == 0.0
    assert per_category["DUPLICATE"]["recall"] == 0.0


def test_run_reconciliation_benchmark_small():
    report = run_reconciliation_benchmark(sizes=(20,), repetitions=2, seed=42)
    assert report["repetitions"] == 2
    assert report["seed"] == 42
    assert len(report["results"]) == 1

    entry = report["results"][0]
    assert entry["input_scenario_size"] == 20
    assert entry["actual_outcome_count"] > 0
    assert entry["expected_outcome_count"] > 0
    assert entry["overall_accuracy"] == 1.0
    assert entry["avg_duration_ms"] >= 0
    assert entry["throughput_outcomes_per_sec"] > 0
    for cat in CATEGORIES:
        assert cat in entry["per_category_metrics"]


def test_evaluate_severity_boundaries():
    result = evaluate_severity_boundaries()
    assert result["accuracy"] == 1.0
    assert result["passed"] == result["total_cases"]
    assert result["total_cases"] >= 5


def test_evaluate_fingerprints():
    result = evaluate_fingerprints()
    assert result["stability_passed"] is True
    assert result["distinction_passed"] is True


def test_run_exception_benchmark_small():
    report = run_exception_benchmark(dataset_size=20, repetitions=1, seed=42)
    assert report["severity_boundary_eval"]["accuracy"] == 1.0
    assert report["fingerprint_eval"]["stability_passed"] is True
    assert report["fingerprint_eval"]["distinction_passed"] is True
    dedup = report["deduplication_and_audit"]
    assert dedup["run1_created_exceptions"] > 0
    assert dedup["run2_created_exceptions"] == 0
    assert dedup["deduplication_zero_new_exceptions_on_run2"] is True
    assert dedup["occurrences_correctly_linked"] is True
    assert dedup["audit_history_complete"] is True
