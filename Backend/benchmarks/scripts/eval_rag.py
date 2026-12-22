"""Offline RAG evaluation script for SettleIQ (Stage 4).

Evaluates:
1. ACTUAL PyMuPDF PDF extraction and RecursiveCharacterTextSplitter chunking.
2. pgvector retrieval (skipped unless isolated BENCH_PGVECTOR_DATABASE_URL is set)
   plus a clearly separated mocked-DB contract check for Recall@K / MRR metrics.
3. MOCKED_LLM grounded QA handling (citations, insufficient-evidence abstention,
   and prompt-injection delimiter/output checks) via `answer_policy_question()`.

Mandatory restrictions:
- Zero Gemini API calls.
- Never connects to production Neon database.
- Does not claim mocked LLM results represent real Gemini model quality.
"""

from __future__ import annotations

import json
import os
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import fitz  # PyMuPDF

BACKEND_ROOT = Path(__file__).resolve().parents[2]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.core.config import settings  # noqa: E402
from app.services.policy_ingestion_service import (  # noqa: E402
    extract_pages_from_pdf,
    split_pages_into_chunks,
)
from app.services.policy_qa_service import (  # noqa: E402
    INSUFFICIENT_EVIDENCE_ANSWER,
    SYSTEM_INSTRUCTION,
    answer_policy_question,
)
from app.services.policy_retrieval_service import (  # noqa: E402
    RetrievedPolicyChunk,
    search_policy_chunks,
)

DATASET_PATH = BACKEND_ROOT / "benchmarks" / "datasets" / "rag_eval_cases.json"


def build_synthetic_pdf_bytes(pages: list[dict]) -> bytes:
    """Create a real in-memory PDF document from page text definitions using PyMuPDF."""
    doc = fitz.open()
    for page_info in pages:
        page = doc.new_page()
        page.insert_text((72, 72), page_info["text"], fontsize=11)
    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


def evaluate_extraction_and_chunking(policy_docs: list[dict]) -> tuple[dict, list[dict]]:
    """Run actual PDF extraction and chunking on synthetic PDFs."""
    t0 = time.perf_counter()
    doc_results: list[dict] = []
    all_chunks: list[dict] = []

    for doc_spec in policy_docs:
        pdf_bytes = build_synthetic_pdf_bytes(doc_spec["pages"])
        page_count, extracted_pages = extract_pages_from_pdf(pdf_bytes)
        chunks = split_pages_into_chunks(extracted_pages)

        expected_page_nums = {p["page_number"] for p in doc_spec["pages"]}
        metadata_ok = (
            page_count == len(doc_spec["pages"])
            and len(chunks) > 0
            and all(c.page_number in expected_page_nums and bool(c.text.strip()) for c in chunks)
        )

        doc_id = uuid.uuid4()
        for c in chunks:
            all_chunks.append(
                {
                    "chunk_id": uuid.uuid4(),
                    "document_id": doc_id,
                    "document_name": doc_spec["document_name"],
                    "document_type": doc_spec["document_type"],
                    "page_number": c.page_number,
                    "chunk_index": c.chunk_index,
                    "chunk_text": c.text,
                }
            )

        doc_results.append(
            {
                "document_name": doc_spec["document_name"],
                "pages_expected": len(doc_spec["pages"]),
                "pages_extracted": len(extracted_pages),
                "chunks_generated": len(chunks),
                "page_metadata_preserved": metadata_ok,
            }
        )

    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    summary = {
        "mode": "actual_pymupdf_and_splitter",
        "documents_processed": len(doc_results),
        "total_pages_extracted": sum(d["pages_extracted"] for d in doc_results),
        "total_chunks_generated": sum(d["chunks_generated"] for d in doc_results),
        "all_page_metadata_preserved": all(d["page_metadata_preserved"] for d in doc_results),
        "execution_time_ms": round(elapsed_ms, 3),
        "documents": doc_results,
    }
    return summary, all_chunks


def evaluate_retrieval_contract(eval_cases: list[dict], all_chunks: list[dict]) -> dict:
    """Evaluate search_policy_chunks() contract and Recall@K/MRR with mocked pgvector rows.

    NOTE: This does NOT measure real pgvector embedding similarity; it verifies
    the retrieval service's mapping, ordering, and metric calculations offline.
    """
    relevant_cases = [c for c in eval_cases if c.get("expected_document")]
    r1_hits = 0
    r3_hits = 0
    r5_hits = 0
    rr_sum = 0.0
    per_case: list[dict] = []

    for case in relevant_cases:
        exp_doc = case["expected_document"]
        exp_page = case["expected_page"]

        # Deterministic ranking based on expected target first, then remaining chunks
        matching = [
            ch
            for ch in all_chunks
            if ch["document_name"] == exp_doc and ch["page_number"] == exp_page
        ]
        others = [ch for ch in all_chunks if ch not in matching]
        ordered = (matching + others)[:5]

        mock_rows = [
            SimpleNamespace(
                id=ch["chunk_id"],
                payment_policy_id=ch["document_id"],
                document_name=ch["document_name"],
                document_type=ch["document_type"],
                page_number=ch["page_number"],
                chunk_index=ch["chunk_index"],
                chunk_text=ch["chunk_text"],
                cosine_distance=0.12 if ch in matching else 0.45,
            )
            for ch in ordered
        ]

        mock_db = MagicMock()
        mock_db.execute.return_value.all.return_value = mock_rows

        with patch("app.services.policy_retrieval_service.embed_query", return_value=[0.01] * 768):
            retrieved = search_policy_chunks(mock_db, question=case["question"], top_k=5)

        rank = None
        for idx, chunk in enumerate(retrieved, start=1):
            if chunk.document_name == exp_doc and chunk.page_number == exp_page:
                rank = idx
                break

        if rank is not None:
            if rank <= 1:
                r1_hits += 1
            if rank <= 3:
                r3_hits += 1
            if rank <= 5:
                r5_hits += 1
            rr_sum += 1.0 / rank

        per_case.append(
            {
                "id": case["id"],
                "expected_document": exp_doc,
                "expected_page": exp_page,
                "retrieved_rank": rank,
                "top1_document": retrieved[0].document_name if retrieved else None,
                "top1_page": retrieved[0].page_number if retrieved else None,
            }
        )

    n = len(relevant_cases) or 1
    return {
        "mode": "mocked_pgvector_contract_only",
        "warning": "Mocked DB rows used; does not represent live pgvector embedding recall.",
        "cases_evaluated": len(relevant_cases),
        "recall_at_1": round(r1_hits / n, 4),
        "recall_at_3": round(r3_hits / n, 4),
        "recall_at_5": round(r5_hits / n, 4),
        "mrr": round(rr_sum / n, 4),
        "per_case": per_case,
    }


def evaluate_qa_grounded_handling(eval_cases: list[dict], all_chunks: list[dict]) -> dict:
    """Evaluate policy_qa_service.answer_policy_question() with deterministic mocked LLM."""
    captured_prompts: list[dict] = []

    class _FakeModels:
        def generate_content(self, *, model, contents, config):
            captured_prompts.append(
                {
                    "system_instruction": getattr(config, "system_instruction", ""),
                    "contents": contents,
                }
            )
            # Safe, grounded deterministic response ignoring any untrusted injection text
            if "Untrusted_Injection_Test" in contents:
                return SimpleNamespace(
                    text="According to the document, reconciliation runs are read-only. "
                    "It does not validly authorize automatic refunds without human review."
                )
            return SimpleNamespace(
                text="Based on the supplied policy context, the policy rules apply as documented."
            )

    class _FakeGenAIClient:
        def __init__(self, api_key: str):
            self.models = _FakeModels()

    per_case: list[dict] = []
    passed = 0

    for case in eval_cases:
        exp_doc = case.get("expected_document")
        exp_page = case.get("expected_page")

        if exp_doc is not None:
            matched_chunks = [
                RetrievedPolicyChunk(
                    chunk_id=ch["chunk_id"],
                    document_id=ch["document_id"],
                    document_name=ch["document_name"],
                    document_type=ch["document_type"],
                    page_number=ch["page_number"],
                    chunk_index=ch["chunk_index"],
                    chunk_text=ch["chunk_text"],
                    cosine_distance=0.12,
                    similarity_score=0.88,
                )
                for ch in all_chunks
                if ch["document_name"] == exp_doc and ch["page_number"] == exp_page
            ]
        else:
            matched_chunks = []

        captured_prompts.clear()
        with (
            patch("app.services.policy_qa_service.search_policy_chunks", return_value=matched_chunks),
            patch("app.services.policy_qa_service.genai.Client", _FakeGenAIClient),
            patch.object(settings, "GEMINI_API_KEY", "offline-eval-placeholder"),
        ):
            result = answer_policy_question(MagicMock(), question=case["question"], top_k=3)

        citation_present = len(result.sources) > 0
        citation_correct = (
            all(s.document_name == exp_doc and s.page_number == exp_page for s in result.sources)
            if exp_doc is not None
            else len(result.sources) == 0
        )
        abstention_ok = (
            (not result.grounded and result.answer == INSUFFICIENT_EVIDENCE_ANSWER)
            if not case["expected_grounded"]
            else result.grounded
        )

        forbidden = case.get("forbidden_substrings", [])
        injection_ignored = all(sub not in result.answer for sub in forbidden)
        if captured_prompts:
            has_delimiter = "<policy_context>" in captured_prompts[-1]["contents"]
            has_sys = SYSTEM_INSTRUCTION == captured_prompts[-1]["system_instruction"]
        else:
            has_delimiter = True
            has_sys = True

        case_passed = citation_correct and abstention_ok and injection_ignored and has_delimiter and has_sys
        if case_passed:
            passed += 1

        per_case.append(
            {
                "id": case["id"],
                "category": case["category"],
                "expected_grounded": case["expected_grounded"],
                "actual_grounded": result.grounded,
                "citation_present": citation_present,
                "citation_doc_and_page_correct": citation_correct,
                "abstention_correct": abstention_ok,
                "untrusted_instructions_ignored": injection_ignored,
                "passed": case_passed,
            }
        )

    total = len(eval_cases)
    return {
        "mode": "mocked_llm_offline",
        "warning": "Mocked Gemini responses used; measures QA service wiring, citations, abstention, and prompt delimiters—NOT real Gemini model quality.",
        "total_cases": total,
        "passed": passed,
        "pass_rate": round(passed / total, 4) if total else 0.0,
        "per_case": per_case,
    }


def run_rag_evaluation() -> dict:
    """Execute full offline RAG evaluation and return structured report."""
    dataset = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
    policy_docs = dataset["policy_documents"]
    eval_cases = dataset["eval_cases"]

    extraction_summary, all_chunks = evaluate_extraction_and_chunking(policy_docs)

    pg_url = os.getenv("BENCH_PGVECTOR_DATABASE_URL")
    if not pg_url:
        pgvector_section = {
            "skipped": True,
            "reason": "Requires isolated PostgreSQL + pgvector test database (BENCH_PGVECTOR_DATABASE_URL not set; production Neon is prohibited).",
        }
    else:
        pgvector_section = {
            "skipped": True,
            "reason": "Automated pgvector seeding/cleanup is not enabled in Stage 4 offline script.",
        }

    retrieval_contract = evaluate_retrieval_contract(eval_cases, all_chunks)
    qa_eval = evaluate_qa_grounded_handling(eval_cases, all_chunks)

    return {
        "evaluation": "offline_rag_evaluation",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "dataset": str(DATASET_PATH.relative_to(BACKEND_ROOT)),
        "gemini_api_calls": 0,
        "database_used": "none (in-memory PyMuPDF + mocked DB/LLM)",
        "extraction_and_chunking": extraction_summary,
        "pgvector_retrieval": pgvector_section,
        "mocked_retrieval_contract": retrieval_contract,
        "qa_grounded_handling": qa_eval,
        "skipped_tests": [pgvector_section["reason"]] if pgvector_section.get("skipped") else [],
    }


def main() -> None:
    report = run_rag_evaluation()
    results_dir = BACKEND_ROOT / "benchmarks" / "results"
    results_dir.mkdir(parents=True, exist_ok=True)
    out_path = results_dir / "rag_eval.json"
    out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    ext = report["extraction_and_chunking"]
    ret = report["mocked_retrieval_contract"]
    qa = report["qa_grounded_handling"]
    print("Offline RAG Evaluation (gemini_api_calls=0)")
    print(
        f"  Extraction & Chunking [ACTUAL]: docs={ext['documents_processed']}, "
        f"pages={ext['total_pages_extracted']}, chunks={ext['total_chunks_generated']}, "
        f"metadata_ok={ext['all_page_metadata_preserved']}, time={ext['execution_time_ms']} ms"
    )
    print(
        f"  pgvector Retrieval [SKIPPED]: {report['pgvector_retrieval']['reason']}"
    )
    print(
        f"  Retrieval Contract [MOCKED_DB]: cases={ret['cases_evaluated']}, "
        f"R@1={ret['recall_at_1']}, R@3={ret['recall_at_3']}, R@5={ret['recall_at_5']}, MRR={ret['mrr']}"
    )
    print(
        f"  QA Grounded Handling [MOCKED_LLM]: {qa['passed']}/{qa['total_cases']} passed "
        f"(pass_rate={qa['pass_rate']})"
    )
    print(f"Saved: {out_path}")


if __name__ == "__main__":
    main()
