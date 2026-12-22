# SettleIQ k6 API Load Testing (Stage 3)

## Overview
This directory contains the isolated test server launcher and k6 load test script for benchmarking SettleIQ's FastAPI HTTP endpoints without touching the production Neon PostgreSQL database or calling Gemini.

## Files
- `run_test_server.py`: Launches FastAPI with `app.dependency_overrides[get_db]` pointed at a temporary WAL-mode SQLite database seeded with deterministic synthetic records (`seed=42`). Automatically cleans up the temporary DB on exit.
- `api_load_test.js`: k6 load test covering 3 scenarios:
  - **Scenario A (`health_check`)**: Staged 1 → 5 → 10 VUs on `GET /health`.
  - **Scenario B (`read_heavy_operations`)**: Staged 1 → 5 → 10 VUs rotating across `GET /api/v1/analytics/overview`, `GET /api/v1/payments`, `GET /api/v1/exceptions`, and `GET /api/v1/investigations`.
  - **Scenario C (`reconciliation_creation`)**: Controlled 3 sequential iterations on `POST /api/v1/reconciliation/runs`.

## How to Run

### Option 1: Single-command automated run
```powershell
cd Backend
uv run python benchmarks/k6/run_test_server.py --run-k6
```

### Option 2: Manual two-terminal run
Terminal 1 (isolated server):
```powershell
cd Backend
uv run python benchmarks/k6/run_test_server.py --port 8010 --dataset-size 200
```

Terminal 2 (k6):
```powershell
cd Backend
k6 run --out json=benchmarks/results/k6_raw.json benchmarks/k6/api_load_test.js
```

## Outputs
- `benchmarks/results/k6_raw.json`: Raw k6 time-series JSON output.
- `benchmarks/results/k6_summary.json`: Structured per-endpoint summary (requests, success/failure counts, error rate, p50/p95/p99 latency, RPS, and environment metadata).

## Local SQLite vs. Production Neon PostgreSQL
- **Important**: These measurements reflect local HTTP + FastAPI + Pydantic serialization + local SQLite (WAL mode) performance on loopback (`127.0.0.1`).
- They **do not** measure network latency to Neon PostgreSQL, PostgreSQL connection pooling, concurrent MVCC locking, or production infrastructure capacity.
- Thresholds in `api_load_test.js` are diagnostic targets only, not proof of production readiness.
