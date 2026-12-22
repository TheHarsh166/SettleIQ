# SettleIQ Benchmarks & Offline Evaluation

This directory contains reproducible benchmarking and offline evaluation scripts for SettleIQ.
**None of these scripts connect to the production Neon database or make live Gemini API calls.**

## Directory Structure
- `datasets/synthetic_generators.py`: Deterministic synthetic payment/gateway/settlement dataset generator (`seed=42`).
- `datasets/rag_eval_cases.json`: Labeled RAG evaluation cases (relevant, irrelevant, insufficient evidence, and prompt injection).
- `scripts/bench_reconciliation.py`: Stage 2 reconciliation engine throughput and classification accuracy benchmark.
- `scripts/bench_exceptions.py`: Stage 2 exception severity, fingerprint, and deduplication benchmark (isolated SQLite `:memory:`).
- `k6/run_test_server.py` & `k6/api_load_test.js`: Stage 3 k6 HTTP load test against an isolated temporary SQLite FastAPI server.
- `scripts/eval_rag.py`: Stage 4 offline RAG extraction, chunking, retrieval contract, and QA handling evaluation.
- `scripts/eval_agent.py`: Stage 4 offline LangGraph investigation agent evaluation (7 scenarios, safety controls, read-only invariants).
- `results/`: Machine-readable JSON outputs (`k6_raw.json` is gitignored due to size).

## Running Each Stage

```powershell
cd Backend

# Stage 2: Reconciliation & Exception Benchmarks
uv run python benchmarks/scripts/bench_reconciliation.py
uv run python benchmarks/scripts/bench_exceptions.py

# Stage 3: k6 API Load Test (requires k6 CLI)
uv run python benchmarks/k6/run_test_server.py --run-k6

# Stage 4: Offline RAG & LangGraph Agent Evaluation
uv run python benchmarks/scripts/eval_rag.py
uv run python benchmarks/scripts/eval_agent.py

# Benchmark & Evaluation Unit Tests
uv run python -m pytest tests/test_stage2_benchmarks.py tests/test_stage3_k6_setup.py tests/test_stage4_eval_scripts.py -v
```

## Actual vs. Mocked vs. Skipped Measurements

| Component | Measurement Type | Notes & Limitations |
|---|---|---|
| Reconciliation engine (`bench_reconciliation.py`) | **Actual** | Calls production `reconcile_records()` on deterministic synthetic datasets (100–10,000 scenarios). |
| Exception detection (`bench_exceptions.py`) | **Actual (SQLite)** | Calls production `compute_fingerprint()`, `classify_severity()`, and `process_reconciliation_exceptions()` on isolated `sqlite:///:memory:`. |
| API load test (`api_load_test.js`) | **Actual local HTTP (SQLite)** | Measures local FastAPI + Pydantic + SQLite (WAL) loopback latency; does **not** reflect production Neon PostgreSQL latency or capacity. |
| PDF extraction & chunking (`eval_rag.py`) | **Actual** | Runs PyMuPDF (`fitz`) + `RecursiveCharacterTextSplitter` on synthetic in-memory PDFs. |
| `pgvector` vector retrieval (`eval_rag.py`) | **Skipped** | Requires an isolated PostgreSQL + `pgvector` test DB (`BENCH_PGVECTOR_DATABASE_URL` not set; production Neon is prohibited). |
| Retrieval contract & QA handling (`eval_rag.py`) | **Mocked DB / Mocked LLM** | Verifies `search_policy_chunks()` mapping, `answer_policy_question()` citations, abstention, and `<policy_context>` delimiters; does **not** measure real Gemini quality. |
| LangGraph agent (`eval_agent.py`) | **Mocked LLM (`FakeBoundLLM`)** | Tests real LangGraph execution, `run_investigation()` persistence on isolated SQLite, tool-call/step limits, and read-only DB invariants. Token counts are **unavailable**. |
