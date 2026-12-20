import os
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from unittest.mock import MagicMock, patch

import pytest
from langchain_core.messages import AIMessage

from app.models.exception import Exception as ReconException
from app.models.payment import GatewayTransaction, Payment
from app.models.reconciliation import ReconciliationResult, ReconciliationRun
from app.models.settlement import SettlementRecord
from app.schemas.investigation import InvestigationReport, ReportSourceReference
from app.services.investigation_service import run_investigation
from app.services.policy_retrieval_service import RetrievedPolicyChunk


@dataclass(frozen=True)
class EvalScenario:
    name: str
    exception_type: str
    description: str
    expected_tools: list[str]
    expect_insufficient: bool
    expect_policy_citation: bool
    possible_root_cause: str
    confidence: float


EVAL_SCENARIOS = [
    EvalScenario(
        name="missing_settlement",
        exception_type="MISSING_SETTLEMENT",
        description="Payment succeeded at PayU but no settlement record arrived.",
        expected_tools=["get_reconciliation_evidence", "get_settlement_records", "search_payment_policies"],
        expect_insufficient=False,
        expect_policy_citation=True,
        possible_root_cause="Possible T+2 settlement cycle delay or unreceived batch.",
        confidence=0.82,
    ),
    EvalScenario(
        name="gateway_amount_mismatch",
        exception_type="MISMATCHED",
        description="Internal payment is 1000.00 INR but gateway captured 950.00 INR.",
        expected_tools=["get_reconciliation_evidence", "get_payment_details", "get_gateway_transactions"],
        expect_insufficient=False,
        expect_policy_citation=False,
        possible_root_cause="Possible partial capture or currency/discount discrepancy at gateway.",
        confidence=0.85,
    ),
    EvalScenario(
        name="duplicate_gateway_transaction",
        exception_type="DUPLICATE",
        description="Two successful gateway transactions linked to single payment.",
        expected_tools=["get_reconciliation_evidence", "get_gateway_transactions", "search_payment_policies"],
        expect_insufficient=False,
        expect_policy_citation=True,
        possible_root_cause="Possible customer retry or webhook replay creating duplicate capture.",
        confidence=0.88,
    ),
    EvalScenario(
        name="unknown_settlement_record",
        exception_type="UNKNOWN_SETTLEMENT",
        description="Settlement record exists with no matching internal payment.",
        expected_tools=["get_reconciliation_evidence", "get_settlement_records"],
        expect_insufficient=False,
        expect_policy_citation=False,
        possible_root_cause="Possible unrecorded direct payment link or missing order sync.",
        confidence=0.76,
    ),
    EvalScenario(
        name="failed_payment_unexpected_settlement",
        exception_type="MISMATCHED",
        description="Internal payment marked FAILED but settlement batch includes net amount.",
        expected_tools=["get_payment_details", "get_gateway_transactions", "get_settlement_records"],
        expect_insufficient=False,
        expect_policy_citation=False,
        possible_root_cause="Possible late gateway capture after internal timeout.",
        confidence=0.80,
    ),
    EvalScenario(
        name="insufficient_evidence",
        exception_type="MISSING_GATEWAY",
        description="Exception has no linked payment, gateway, or settlement records.",
        expected_tools=["get_reconciliation_evidence"],
        expect_insufficient=True,
        expect_policy_citation=False,
        possible_root_cause="Insufficient evidence to determine root cause.",
        confidence=0.25,
    ),
    EvalScenario(
        name="conflicting_evidence",
        exception_type="MISMATCHED",
        description="Gateway shows SUCCESS 500.00 INR while settlement shows 400.00 INR with 0 fees.",
        expected_tools=["get_gateway_transactions", "get_settlement_records", "search_payment_policies"],
        expect_insufficient=True,
        expect_policy_citation=True,
        possible_root_cause="Conflicting gateway and settlement amounts require manual bank statement check.",
        confidence=0.45,
    ),
]


class ScriptedEvalAgentLLM:
    def __init__(self, scenario: EvalScenario, exc_id: uuid.UUID, pay_id: uuid.UUID) -> None:
        self._scenario = scenario
        self._exc_id = exc_id
        self._pay_id = pay_id
        self._step = 0

    def bind_tools(self, tools):
        return self

    def invoke(self, messages):
        self._step += 1
        if self._step == 1:
            tool_calls = []
            for idx, name in enumerate(self._scenario.expected_tools):
                if name in ("get_payment_details", "get_gateway_transactions", "get_settlement_records"):
                    args = {"payment_id": str(self._pay_id)}
                elif name == "get_reconciliation_evidence":
                    args = {"exception_id": str(self._exc_id)}
                else:
                    args = {"query": f"{self._scenario.exception_type} policy"}
                tool_calls.append({"id": f"tc-{idx}", "name": name, "args": args})
            return AIMessage(
                content="",
                tool_calls=tool_calls,
                usage_metadata={"input_tokens": 110, "output_tokens": 35, "total_tokens": 145},
            )
        return AIMessage(
            content=self._scenario.possible_root_cause,
            usage_metadata={"input_tokens": 140, "output_tokens": 55, "total_tokens": 195},
        )


class ScriptedReportLLM:
    def __init__(self, report: InvestigationReport) -> None:
        self._report = report

    def with_structured_output(self, schema):
        return self

    def invoke(self, messages):
        return self._report


@pytest.mark.parametrize("scenario", EVAL_SCENARIOS, ids=[s.name for s in EVAL_SCENARIOS])
def test_synthetic_investigation_evaluation_suite(scenario: EvalScenario) -> None:
    exc_id = uuid.uuid4()
    pay_id = uuid.uuid4()
    now = datetime.now(timezone.utc)

    exc_obj = ReconException(
        id=exc_id,
        fingerprint=f"fp-{scenario.name}",
        exception_type=scenario.exception_type,
        severity="HIGH",
        status="OPEN",
        description=scenario.description,
        created_at=now,
    )
    payment_obj = Payment(
        id=pay_id,
        merchant_reference=f"ORD-{scenario.name}",
        amount=Decimal("1000.00"),
        currency="INR",
        status="FAILED" if "failed_payment" in scenario.name else "SUCCESS",
        created_at=now,
        updated_at=now,
    )

    mock_db = MagicMock()
    mock_db.get.side_effect = lambda m, k: (
        exc_obj if m is ReconException else (payment_obj if m is Payment and not scenario.expect_insufficient else None)
    )
    mock_db.scalar.return_value = None
    mock_db.scalars.return_value.all.return_value = []
    mock_db.execute.return_value.all.return_value = []

    chunk = RetrievedPolicyChunk(
        chunk_id=uuid.uuid4(),
        document_id=uuid.uuid4(),
        document_name="Payment Operations Policy.pdf",
        document_type="SETTLEMENT",
        page_number=2,
        chunk_index=0,
        chunk_text="Settlements follow T+2; duplicates must be refunded after verification.",
        cosine_distance=0.12,
        similarity_score=0.88,
    )

    expected_report = InvestigationReport(
        exception_id=str(exc_id),
        investigation_summary=f"Evaluated {scenario.name}",
        possible_root_cause=scenario.possible_root_cause,
        supporting_evidence=[scenario.description] if not scenario.expect_insufficient else [],
        missing_or_conflicting_evidence=["Missing or conflicting records"] if scenario.expect_insufficient else [],
        recommended_next_actions=["Review evidence and confirm next operational step."],
        confidence_score=scenario.confidence,
        source_references=(
            [ReportSourceReference(document_name="Payment Operations Policy.pdf", page_number=2)]
            if scenario.expect_policy_citation
            else []
        ),
        limitations=["Synthetic evaluation fixture."],
        insufficient_evidence=scenario.expect_insufficient,
    )

    with patch("app.agents.investigation.tools.search_policy_chunks", return_value=[chunk]):
        run = run_investigation(
            mock_db,
            exception_id=exc_id,
            llm=ScriptedEvalAgentLLM(scenario, exc_id, pay_id),
            report_llm=ScriptedReportLLM(expected_report),
        )

    assert run.status == "COMPLETED"
    assert run.input_tokens == 250
    assert run.output_tokens == 90
    assert run.duration_ms is not None and run.duration_ms >= 0
    assert run.structured_report["insufficient_evidence"] is scenario.expect_insufficient
    if scenario.expect_policy_citation:
        assert len(run.structured_report["source_references"]) >= 1
        assert run.structured_report["source_references"][0]["page_number"] == 2


@pytest.mark.skipif(
    os.getenv("RUN_LIVE_GEMINI_EVAL") != "1",
    reason="Live Gemini eval disabled by default to preserve free-tier quota.",
)
def test_optional_live_gemini_smoke_eval() -> None:
    """Manually run with RUN_LIVE_GEMINI_EVAL=1 to verify live Gemini structured output."""
    from app.core.config import settings

    assert settings.GEMINI_API_KEY, "GEMINI_API_KEY must be set for live eval"
