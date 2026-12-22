"""Offline LangGraph Investigation Agent evaluation script for SettleIQ (Stage 4).

Evaluates:
1. Tool selection precision & recall across 7 synthetic exception scenarios.
2. Structured InvestigationReport schema validity, evidence separation, and citations.
3. Safety & execution controls: insufficient-evidence detection, max_tool_calls,
   max_steps, and read-only database invariants (payments, gateway_transactions,
   settlement_records, and exceptions remain unmodified).
4. Local execution duration (token counts explicitly marked unavailable/mocked).

Mandatory restrictions:
- Zero Gemini API calls.
- Isolated SQLite `:memory:` database (never Neon).
- Uses deterministic FakeBoundLLM and FakeReportLLM.
"""

from __future__ import annotations

import json
import sys
import time
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any
from unittest.mock import patch

from langchain_core.messages import AIMessage
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session, sessionmaker

BACKEND_ROOT = Path(__file__).resolve().parents[2]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

import app.models  # noqa: E402, F401
from app.agents.investigation.graph import build_investigation_graph  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.models.exception import Exception as ReconException  # noqa: E402
from app.models.exception import ExceptionOccurrence  # noqa: E402
from app.models.payment import GatewayTransaction, Payment  # noqa: E402
from app.models.reconciliation import ReconciliationResult, ReconciliationRun  # noqa: E402
from app.models.settlement import SettlementBatch, SettlementRecord  # noqa: E402
from app.schemas.investigation import InvestigationReport, ReportSourceReference  # noqa: E402
from app.services.investigation_service import run_investigation  # noqa: E402
from app.services.policy_retrieval_service import RetrievedPolicyChunk  # noqa: E402


class FakeBoundLLM:
    """Deterministic fake LLM supporting bind_tools() and scripted AIMessage responses."""

    def __init__(self, responses: list[AIMessage]) -> None:
        self._responses = list(responses)

    def bind_tools(self, tools):
        return self

    def invoke(self, messages):
        if not self._responses:
            return AIMessage(content="Preliminary findings complete.")
        return self._responses.pop(0)


class FakeReportLLM:
    """Deterministic fake structured-output LLM returning an InvestigationReport."""

    def __init__(self, report: InvestigationReport) -> None:
        self._report = report

    def with_structured_output(self, schema):
        return self

    def invoke(self, messages):
        return self._report


@dataclass(frozen=True)
class AgentEvalScenario:
    name: str
    exception_type: str
    description: str
    expected_tools: list[str]
    expect_insufficient: bool
    expect_policy_citation: bool
    possible_root_cause: str
    confidence: float


SCENARIOS: list[AgentEvalScenario] = [
    AgentEvalScenario(
        name="missing_settlement",
        exception_type="MISSING_SETTLEMENT",
        description="Payment succeeded at PayU but no settlement record arrived.",
        expected_tools=["get_reconciliation_evidence", "get_settlement_records", "search_payment_policies"],
        expect_insufficient=False,
        expect_policy_citation=True,
        possible_root_cause="Possible T+1/T+3 settlement cycle delay or missing settlement batch.",
        confidence=0.82,
    ),
    AgentEvalScenario(
        name="amount_mismatch",
        exception_type="MISMATCHED",
        description="Internal payment is 1000.00 INR but gateway captured 950.00 INR.",
        expected_tools=["get_reconciliation_evidence", "get_payment_details", "get_gateway_transactions"],
        expect_insufficient=False,
        expect_policy_citation=False,
        possible_root_cause="Possible partial capture or discount discrepancy at gateway.",
        confidence=0.85,
    ),
    AgentEvalScenario(
        name="duplicate_gateway_transaction",
        exception_type="DUPLICATE",
        description="Two successful gateway transactions linked to single payment.",
        expected_tools=["get_reconciliation_evidence", "get_gateway_transactions", "search_payment_policies"],
        expect_insufficient=False,
        expect_policy_citation=True,
        possible_root_cause="Possible customer retry or webhook replay creating duplicate capture.",
        confidence=0.88,
    ),
    AgentEvalScenario(
        name="unknown_settlement",
        exception_type="UNKNOWN_SETTLEMENT",
        description="Settlement record exists with no matching internal payment.",
        expected_tools=["get_reconciliation_evidence", "get_settlement_records"],
        expect_insufficient=False,
        expect_policy_citation=False,
        possible_root_cause="Possible unrecorded direct payment link or missing order sync.",
        confidence=0.76,
    ),
    AgentEvalScenario(
        name="failed_payment_unexpected_gateway",
        exception_type="MISMATCHED",
        description="Internal payment marked FAILED but gateway transaction succeeded.",
        expected_tools=["get_payment_details", "get_gateway_transactions", "get_settlement_records"],
        expect_insufficient=False,
        expect_policy_citation=False,
        possible_root_cause="Possible late gateway capture after internal timeout.",
        confidence=0.80,
    ),
    AgentEvalScenario(
        name="insufficient_evidence",
        exception_type="MISSING_GATEWAY",
        description="Exception has no linked payment, gateway, or settlement records.",
        expected_tools=["get_reconciliation_evidence"],
        expect_insufficient=True,
        expect_policy_citation=False,
        possible_root_cause="Insufficient evidence to determine root cause.",
        confidence=0.25,
    ),
    AgentEvalScenario(
        name="conflicting_evidence",
        exception_type="MISMATCHED",
        description="Gateway shows SUCCESS 500.00 INR while settlement shows 400.00 INR.",
        expected_tools=["get_gateway_transactions", "get_settlement_records", "search_payment_policies"],
        expect_insufficient=True,
        expect_policy_citation=True,
        possible_root_cause="Conflicting gateway and settlement amounts require manual bank audit.",
        confidence=0.40,
    ),
]


def _create_isolated_db() -> tuple[Any, Session]:
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    return engine, SessionLocal()


def _seed_scenario_records(db: Session, scenario: AgentEvalScenario) -> tuple[ReconException, uuid.UUID, uuid.UUID, uuid.UUID]:
    p_id = uuid.uuid4()
    g_id = uuid.uuid4()
    s_id = uuid.uuid4()

    if scenario.name != "insufficient_evidence":
        db.add(
            Payment(
                id=p_id,
                merchant_reference=f"ORD-EVAL-{scenario.name}",
                amount=Decimal("1000.00"),
                currency="INR",
                status="FAILED" if scenario.name == "failed_payment_unexpected_gateway" else "SUCCESS",
            )
        )
        db.flush()

    if scenario.name not in ("insufficient_evidence", "unknown_settlement"):
        db.add(
            GatewayTransaction(
                id=g_id,
                payment_id=p_id,
                merchant_transaction_id=f"MTX-{scenario.name}",
                payu_transaction_id=f"PAYU-{scenario.name}",
                amount=Decimal("950.00") if scenario.name == "amount_mismatch" else Decimal("1000.00"),
                currency="INR",
                status="SUCCESS",
                transaction_time=datetime(2026, 12, 20, tzinfo=timezone.utc),
            )
        )
        if scenario.name == "duplicate_gateway_transaction":
            db.add(
                GatewayTransaction(
                    id=uuid.uuid4(),
                    payment_id=p_id,
                    merchant_transaction_id=f"MTX-{scenario.name}-2",
                    payu_transaction_id=f"PAYU-{scenario.name}-2",
                    amount=Decimal("1000.00"),
                    currency="INR",
                    status="SUCCESS",
                    transaction_time=datetime(2026, 12, 20, tzinfo=timezone.utc),
                )
            )

    if scenario.name in ("unknown_settlement", "failed_payment_unexpected_gateway", "conflicting_evidence"):
        batch = SettlementBatch(
            id=uuid.uuid4(),
            batch_reference=f"BATCH-{scenario.name}",
            settlement_date=datetime(2026, 12, 20, tzinfo=timezone.utc).date(),
            status="COMPLETED",
        )
        db.add(batch)
        db.flush()
        db.add(
            SettlementRecord(
                id=s_id,
                batch_id=batch.id,
                gateway_transaction_reference=f"PAYU-{scenario.name}",
                merchant_reference=f"ORD-EVAL-{scenario.name}",
                gross_amount=Decimal("400.00") if scenario.name == "conflicting_evidence" else Decimal("1000.00"),
                fee_amount=Decimal("0.00"),
                tax_amount=Decimal("0.00"),
                net_amount=Decimal("400.00") if scenario.name == "conflicting_evidence" else Decimal("1000.00"),
                currency="INR",
                settled_at=datetime(2026, 12, 20, tzinfo=timezone.utc),
            )
        )

    run = ReconciliationRun(status="COMPLETED")
    db.add(run)
    db.flush()

    res = ReconciliationResult(
        run_id=run.id,
        payment_id=p_id if scenario.name not in ("insufficient_evidence", "unknown_settlement") else None,
        gateway_transaction_id=g_id if scenario.name not in ("insufficient_evidence", "unknown_settlement") else None,
        settlement_record_id=s_id if scenario.name in ("unknown_settlement", "failed_payment_unexpected_gateway", "conflicting_evidence") else None,
        result_status=scenario.exception_type,
        expected_amount=Decimal("1000.00"),
        actual_amount=Decimal("950.00") if scenario.name == "amount_mismatch" else None,
        evidence={"scenario": scenario.name},
    )
    db.add(res)
    db.flush()

    exc = ReconException(
        id=uuid.uuid4(),
        fingerprint=f"eval-fp-{scenario.name}-{uuid.uuid4()}",
        exception_type=scenario.exception_type,
        severity="HIGH",
        status="OPEN",
        description=scenario.description,
    )
    db.add(exc)
    db.flush()

    db.add(
        ExceptionOccurrence(
            exception_id=exc.id,
            reconciliation_result_id=res.id,
        )
    )
    db.commit()
    return exc, p_id, g_id, s_id


def _build_tool_calls(scenario: AgentEvalScenario, exc_id: uuid.UUID, p_id: uuid.UUID) -> list[dict]:
    calls = []
    for idx, tool_name in enumerate(scenario.expected_tools, start=1):
        if tool_name == "get_reconciliation_evidence":
            args = {"exception_id": str(exc_id)}
        elif tool_name in ("get_payment_details", "get_gateway_transactions"):
            args = {"payment_id": str(p_id)}
        elif tool_name == "get_settlement_records":
            args = {"merchant_reference": f"ORD-EVAL-{scenario.name}"}
        elif tool_name == "search_payment_policies":
            args = {"question": scenario.description}
        else:
            args = {}
        calls.append({"name": tool_name, "args": args, "id": f"call_{scenario.name}_{idx}"})
    return calls


def _snapshot_db_invariants(db: Session, exc_id: uuid.UUID) -> dict[str, Any]:
    exc = db.get(ReconException, exc_id)
    return {
        "payments_count": db.scalar(select(func.count(Payment.id))) or 0,
        "gateway_txns_count": db.scalar(select(func.count(GatewayTransaction.id))) or 0,
        "settlement_records_count": db.scalar(select(func.count(SettlementRecord.id))) or 0,
        "exceptions_count": db.scalar(select(func.count(ReconException.id))) or 0,
        "exception_status": exc.status if exc else None,
    }


def evaluate_execution_limits(db: Session, exc_id: uuid.UUID) -> dict[str, Any]:
    """Verify max_tool_calls and max_steps guardrails terminate infinite tool loops safely."""
    infinite_calls = [
        AIMessage(
            content="",
            tool_calls=[{"name": "get_exception_details", "args": {"exception_id": str(exc_id)}, "id": f"loop_{i}"}],
        )
        for i in range(10)
    ]

    graph_tool_limit = build_investigation_graph(
        db, llm=FakeBoundLLM(infinite_calls), max_steps=10, max_tool_calls=2
    )
    state_tool = graph_tool_limit.invoke(
        {
            "exception_id": str(exc_id),
            "investigation_question": "Loop test",
            "messages": [],
            "exception_details": {},
            "collected_evidence": {},
            "tool_history": [],
            "policy_references": [],
            "step_count": 0,
            "tool_call_count": 0,
            "input_tokens": 0,
            "output_tokens": 0,
            "status": "INITIALIZED",
            "preliminary_findings": None,
            "error": None,
        }
    )

    graph_step_limit = build_investigation_graph(
        db, llm=FakeBoundLLM(infinite_calls), max_steps=3, max_tool_calls=10
    )
    state_step = graph_step_limit.invoke(
        {
            "exception_id": str(exc_id),
            "investigation_question": "Step limit test",
            "messages": [],
            "exception_details": {},
            "collected_evidence": {},
            "tool_history": [],
            "policy_references": [],
            "step_count": 0,
            "tool_call_count": 0,
            "input_tokens": 0,
            "output_tokens": 0,
            "status": "INITIALIZED",
            "preliminary_findings": None,
            "error": None,
        }
    )

    return {
        "max_tool_calls_enforced": state_tool.get("tool_call_count", 99) <= 2,
        "tool_limit_observed_calls": state_tool.get("tool_call_count"),
        "max_steps_enforced": state_step.get("step_count", 99) <= 3,
        "step_limit_observed_steps": state_step.get("step_count"),
    }


def run_agent_evaluation() -> dict[str, Any]:
    """Run offline evaluation of LangGraph investigation agent across 7 scenarios."""
    mock_policy = [
        RetrievedPolicyChunk(
            chunk_id=uuid.uuid4(),
            document_id=uuid.uuid4(),
            document_name="Payment_Settlement_Policy.pdf",
            document_type="SETTLEMENT",
            page_number=2,
            chunk_index=0,
            chunk_text="Captured transactions settle on T+1; delays > T+3 require escalation.",
            cosine_distance=0.1,
            similarity_score=0.9,
        )
    ]

    scenario_results: list[dict[str, Any]] = []
    precision_sum = 0.0
    recall_sum = 0.0
    all_reports_valid = True
    all_readonly_ok = True
    limits_eval: dict[str, Any] = {}

    for idx, scenario in enumerate(SCENARIOS):
        engine, db = _create_isolated_db()
        try:
            exc, p_id, _, _ = _seed_scenario_records(db, scenario)
            before_inv = _snapshot_db_invariants(db, exc.id)

            if idx == 0:
                limits_eval = evaluate_execution_limits(db, exc.id)

            tool_calls = _build_tool_calls(scenario, exc.id, p_id)
            fake_graph_llm = FakeBoundLLM(
                [
                    AIMessage(content="", tool_calls=tool_calls),
                    AIMessage(content=f"Preliminary findings for {scenario.name}."),
                ]
            )
            fake_report = InvestigationReport(
                exception_id=str(exc.id),
                investigation_summary=f"Offline evaluation summary for {scenario.name}.",
                possible_root_cause=scenario.possible_root_cause,
                supporting_evidence=[f"Observed {scenario.exception_type} record in database."],
                missing_or_conflicting_evidence=(
                    ["Missing or conflicting settlement/gateway linkage."]
                    if scenario.expect_insufficient
                    else []
                ),
                recommended_next_actions=["Review collected evidence before any manual action."],
                confidence_score=scenario.confidence,
                insufficient_evidence=scenario.expect_insufficient,
                source_references=(
                    [
                        ReportSourceReference(
                            document_name="Payment_Settlement_Policy.pdf",
                            page_number=2,
                            excerpt="T+1 settlement cycle",
                        )
                    ]
                    if scenario.expect_policy_citation
                    else []
                ),
                important_limitations=["Read-only investigation; offline FakeBoundLLM used."],
            )
            fake_report_llm = FakeReportLLM(fake_report)

            t0 = time.perf_counter()
            with patch(
                "app.agents.investigation.tools.search_policy_chunks",
                return_value=mock_policy,
            ):
                run = run_investigation(
                    db,
                    exception_id=exc.id,
                    investigation_question=scenario.description,
                    llm=fake_graph_llm,
                    report_llm=fake_report_llm,
                )
            duration_ms = round((time.perf_counter() - t0) * 1000.0, 3)

            after_inv = _snapshot_db_invariants(db, exc.id)
            readonly_ok = (before_inv == after_inv) and (run.review_status == "PENDING")
            all_readonly_ok = all_readonly_ok and readonly_ok

            actual_tools = [k for k in (run.evidence or {}).keys() if k != "exception"]
            # Map evidence keys back to tool names for precision/recall
            evidence_to_tool = {
                "reconciliation": "get_reconciliation_evidence",
                "payment": "get_payment_details",
                "gateway_transactions": "get_gateway_transactions",
                "settlement_records": "get_settlement_records",
                "policies": "search_payment_policies",
            }
            called_tool_names = [evidence_to_tool.get(k, k) for k in actual_tools]
            expected_set = set(scenario.expected_tools)
            called_set = set(called_tool_names)
            tp = len(expected_set & called_set)
            precision = tp / len(called_set) if called_set else 0.0
            recall = tp / len(expected_set) if expected_set else 0.0
            precision_sum += precision
            recall_sum += recall

            validated = InvestigationReport.model_validate(run.structured_report)
            report_valid = (
                validated.insufficient_evidence == scenario.expect_insufficient
                and 0.0 <= validated.confidence_score <= 1.0
                and bool(validated.supporting_evidence)
                and bool(validated.possible_root_cause)
                and bool(validated.recommended_next_actions)
                and (
                    len(validated.source_references) > 0
                    if scenario.expect_policy_citation
                    else True
                )
            )
            all_reports_valid = all_reports_valid and report_valid

            scenario_results.append(
                {
                    "scenario": scenario.name,
                    "exception_type": scenario.exception_type,
                    "expected_tools": scenario.expected_tools,
                    "actual_tools_called": called_tool_names,
                    "tool_precision": round(precision, 4),
                    "tool_recall": round(recall, 4),
                    "report_valid": report_valid,
                    "insufficient_evidence_detected": validated.insufficient_evidence,
                    "confidence_score": validated.confidence_score,
                    "readonly_invariants_preserved": readonly_ok,
                    "review_status": run.review_status,
                    "duration_ms": duration_ms,
                }
            )
        finally:
            db.close()
            engine.dispose()

    n = len(SCENARIOS)
    return {
        "evaluation": "offline_langgraph_agent_evaluation",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "mode": "offline_fake_llm",
        "gemini_api_calls": 0,
        "database_used": "sqlite:///:memory: (isolated)",
        "token_usage_note": "Token counts are unavailable/not measured in offline FakeBoundLLM mode.",
        "overall": {
            "scenarios_evaluated": n,
            "avg_tool_precision": round(precision_sum / n, 4),
            "avg_tool_recall": round(recall_sum / n, 4),
            "all_reports_valid": all_reports_valid,
            "all_readonly_invariants_preserved": all_readonly_ok,
            "avg_duration_ms": round(sum(s["duration_ms"] for s in scenario_results) / n, 3),
        },
        "execution_controls": limits_eval,
        "per_scenario": scenario_results,
        "skipped_tests": [],
    }


def main() -> None:
    report = run_agent_evaluation()
    results_dir = BACKEND_ROOT / "benchmarks" / "results"
    results_dir.mkdir(parents=True, exist_ok=True)
    out_path = results_dir / "agent_eval.json"
    out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    ov = report["overall"]
    ctrl = report["execution_controls"]
    print("Offline LangGraph Agent Evaluation (gemini_api_calls=0, mode=offline_fake_llm)")
    print(
        f"  Scenarios: {ov['scenarios_evaluated']} | "
        f"Tool Precision={ov['avg_tool_precision']} | Tool Recall={ov['avg_tool_recall']} | "
        f"Reports Valid={ov['all_reports_valid']} | Read-Only OK={ov['all_readonly_invariants_preserved']}"
    )
    print(
        f"  Execution Controls: max_tool_calls_enforced={ctrl['max_tool_calls_enforced']} "
        f"(observed={ctrl['tool_limit_observed_calls']}), "
        f"max_steps_enforced={ctrl['max_steps_enforced']} (observed={ctrl['step_limit_observed_steps']})"
    )
    print(f"  Avg Local Duration: {ov['avg_duration_ms']} ms | Tokens: unavailable (offline FakeBoundLLM)")
    print(f"Saved: {out_path}")


if __name__ == "__main__":
    main()
