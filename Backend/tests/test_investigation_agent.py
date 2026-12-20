import uuid
from datetime import datetime, timezone
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage
from sqlalchemy.exc import OperationalError

from app.agents.investigation.graph import build_investigation_graph
from app.agents.investigation.tools import create_investigation_tools
from app.db.session import get_db
from app.main import app
from app.models.exception import Exception as ReconException
from app.models.payment import GatewayTransaction, Payment
from app.models.reconciliation import ReconciliationResult, ReconciliationRun
from app.models.settlement import SettlementRecord
from app.services.policy_retrieval_service import RetrievedPolicyChunk


class FakeBoundLLM:
    """Deterministic fake LLM supporting bind_tools() and scripted AIMessage responses."""

    def __init__(self, responses: list[AIMessage | Exception]) -> None:
        self._responses = list(responses)
        self.calls: list[list] = []

    def bind_tools(self, tools):
        return self

    def invoke(self, messages):
        self.calls.append(messages)
        if not self._responses:
            return AIMessage(content="Preliminary findings complete.")
        item = self._responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


def _make_exception(exc_id: uuid.UUID | None = None) -> ReconException:
    return ReconException(
        id=exc_id or uuid.uuid4(),
        fingerprint="fp-123",
        exception_type="MISSING_SETTLEMENT",
        severity="HIGH",
        status="OPEN",
        description="Payment succeeded at gateway but missing from settlement batch.",
        created_at=datetime.now(timezone.utc),
    )


def _initial_state(exception_id: str, question: str = "") -> dict:
    return {
        "exception_id": exception_id,
        "investigation_question": question,
        "messages": [],
        "exception_details": {},
        "collected_evidence": {},
        "tool_history": [],
        "policy_references": [],
        "step_count": 0,
        "tool_call_count": 0,
        "status": "INITIALIZED",
        "preliminary_findings": None,
        "error": None,
    }


def test_valid_exception_investigation_with_multiple_tools() -> None:
    exc_id = uuid.uuid4()
    pay_id = uuid.uuid4()
    exc_obj = _make_exception(exc_id)
    payment_obj = Payment(
        id=pay_id,
        merchant_reference="ORD-1001",
        amount=Decimal("2500.00"),
        currency="INR",
        status="SUCCESS",
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )

    mock_db = MagicMock()
    mock_db.get.side_effect = lambda model, key: {
        (ReconException, exc_id): exc_obj,
        (Payment, pay_id): payment_obj,
    }.get((model, key))

    fake_llm = FakeBoundLLM(
        [
            AIMessage(
                content="",
                tool_calls=[
                    {"id": "c1", "name": "get_payment_details", "args": {"payment_id": str(pay_id)}},
                    {"id": "c2", "name": "search_payment_policies", "args": {"query": "settlement SLA"}},
                ],
            ),
            AIMessage(content="Payment ORD-1001 succeeded for 2500.00 INR; settlement SLA is T+2 days."),
        ]
    )

    chunk = RetrievedPolicyChunk(
        chunk_id=uuid.uuid4(),
        document_id=uuid.uuid4(),
        document_name="Settlement Policy.pdf",
        document_type="SETTLEMENT",
        page_number=3,
        chunk_index=1,
        chunk_text="Settlements occur on T+2 business days.",
        cosine_distance=0.1,
        similarity_score=0.9,
    )

    with patch("app.agents.investigation.tools.search_policy_chunks", return_value=[chunk]):
        graph = build_investigation_graph(mock_db, llm=fake_llm)
        result = graph.invoke(_initial_state(str(exc_id), "Why is settlement missing?"))

    assert result["status"] == "COMPLETED"
    assert "payment" in result["collected_evidence"]
    assert "policies" in result["collected_evidence"]
    assert len(result["tool_history"]) == 2
    assert len(result["policy_references"]) == 1
    assert result["policy_references"][0]["document_name"] == "Settlement Policy.pdf"
    assert "ORD-1001" in (result["preliminary_findings"] or "")


def test_missing_exception_fails_fast() -> None:
    mock_db = MagicMock()
    mock_db.get.return_value = None
    fake_llm = FakeBoundLLM([])

    graph = build_investigation_graph(mock_db, llm=fake_llm)
    missing_id = str(uuid.uuid4())
    result = graph.invoke(_initial_state(missing_id))

    assert result["status"] == "FAILED"
    assert "not found" in (result["error"] or "").lower()
    assert fake_llm.calls == []  # LLM never called for missing exception


def test_agent_completes_without_tools_when_appropriate() -> None:
    exc_id = uuid.uuid4()
    mock_db = MagicMock()
    mock_db.get.return_value = _make_exception(exc_id)
    fake_llm = FakeBoundLLM(
        [AIMessage(content="Exception metadata is sufficient; awaiting T+2 batch.")]
    )

    graph = build_investigation_graph(mock_db, llm=fake_llm)
    result = graph.invoke(_initial_state(str(exc_id)))

    assert result["status"] == "COMPLETED"
    assert result["tool_history"] == []
    assert result["tool_call_count"] == 0
    assert "awaiting T+2" in (result["preliminary_findings"] or "")


def test_tools_are_read_only_and_handle_missing_records() -> None:
    mock_db = MagicMock()
    mock_db.get.return_value = None
    mock_db.scalars.return_value.all.return_value = []
    mock_db.execute.return_value.all.return_value = []

    tools = {t.name: t for t in create_investigation_tools(mock_db)}
    assert set(tools.keys()) == {
        "get_exception_details",
        "get_payment_details",
        "get_gateway_transactions",
        "get_settlement_records",
        "get_reconciliation_evidence",
        "search_payment_policies",
    }

    pay_res = tools["get_payment_details"].invoke({"payment_id": str(uuid.uuid4())})
    assert pay_res["found"] is False

    gw_res = tools["get_gateway_transactions"].invoke({"payment_id": str(uuid.uuid4())})
    assert gw_res["found"] is False
    assert gw_res["transactions"] == []

    settle_res = tools["get_settlement_records"].invoke({"merchant_reference": "MISSING"})
    assert settle_res["found"] is False

    recon_res = tools["get_reconciliation_evidence"].invoke({"exception_id": str(uuid.uuid4())})
    assert recon_res["found"] is False

    # Verify strictly read-only: no add, delete, commit, or flush
    mock_db.add.assert_not_called()
    mock_db.delete.assert_not_called()
    mock_db.commit.assert_not_called()


def test_database_tool_failure_handled_gracefully() -> None:
    mock_db = MagicMock()
    mock_db.get.side_effect = OperationalError("SELECT 1", {}, Exception("connection lost"))

    tools = {t.name: t for t in create_investigation_tools(mock_db)}
    res = tools["get_payment_details"].invoke({"payment_id": str(uuid.uuid4())})

    assert res["found"] is False
    assert "Database error" in res["error"]


def test_gemini_api_failure_handled_safely() -> None:
    exc_id = uuid.uuid4()
    mock_db = MagicMock()
    mock_db.get.return_value = _make_exception(exc_id)
    fake_llm = FakeBoundLLM([RuntimeError("429 RESOURCE_EXHAUSTED")])

    graph = build_investigation_graph(mock_db, llm=fake_llm)
    result = graph.invoke(_initial_state(str(exc_id)))

    assert result["status"] == "FAILED"
    assert "LLM provider error" in (result["error"] or "")


def test_max_execution_limits_enforced() -> None:
    exc_id = uuid.uuid4()
    pay_id = uuid.uuid4()
    mock_db = MagicMock()
    mock_db.get.return_value = _make_exception(exc_id)

    # Request 2 tool calls when max_tool_calls=1
    fake_llm = FakeBoundLLM(
        [
            AIMessage(
                content="",
                tool_calls=[
                    {"id": "c1", "name": "get_payment_details", "args": {"payment_id": str(pay_id)}},
                    {"id": "c2", "name": "get_gateway_transactions", "args": {"payment_id": str(pay_id)}},
                ],
            )
        ]
    )

    graph = build_investigation_graph(mock_db, llm=fake_llm, max_tool_calls=1)
    result = graph.invoke(_initial_state(str(exc_id)))

    assert result["status"] == "STOPPED_LIMIT_REACHED"
    assert "Maximum tool call limit" in (result["error"] or "")


def test_tool_loop_prevention() -> None:
    exc_id = uuid.uuid4()
    pay_id = str(uuid.uuid4())
    mock_db = MagicMock()
    mock_db.get.side_effect = lambda model, key: (
        _make_exception(exc_id) if model is ReconException else None
    )

    # LLM tries to call the exact same tool with exact same args twice
    fake_llm = FakeBoundLLM(
        [
            AIMessage(
                content="",
                tool_calls=[{"id": "c1", "name": "get_payment_details", "args": {"payment_id": pay_id}}],
            ),
            AIMessage(
                content="",
                tool_calls=[{"id": "c2", "name": "get_payment_details", "args": {"payment_id": pay_id}}],
            ),
        ]
    )

    graph = build_investigation_graph(mock_db, llm=fake_llm)
    result = graph.invoke(_initial_state(str(exc_id)))

    assert result["status"] == "STOPPED_LIMIT_REACHED"
    assert "repeated tool loop" in (result["error"] or "").lower()
    assert len(result["tool_history"]) == 1


def test_preview_endpoint_returns_evidence_and_404_on_missing() -> None:
    exc_id = uuid.uuid4()
    mock_db = MagicMock()

    def _override_get_db():
        yield mock_db

    app.dependency_overrides[get_db] = _override_get_db
    client = TestClient(app)

    try:
        fake_graph = MagicMock()
        fake_graph.invoke.return_value = {
            "status": "COMPLETED",
            "collected_evidence": {"exception": {"exception_id": str(exc_id)}},
            "tool_history": [{"tool_name": "get_exception_details", "args": {}, "status": "OK"}],
            "policy_references": [],
            "preliminary_findings": "No settlement record found yet.",
            "error": None,
        }
        with patch("app.api.v1.investigations.build_investigation_graph", return_value=fake_graph):
            resp = client.post(
                "/api/v1/investigations/preview",
                json={"exception_id": str(exc_id), "investigation_question": "What happened?"},
            )
        assert resp.status_code == 200
        body = resp.json()
        assert body["investigation_status"] == "COMPLETED"
        assert body["preliminary_findings"] == "No settlement record found yet."

        fake_graph.invoke.return_value = {
            "status": "FAILED",
            "error": f"Exception {exc_id} not found.",
        }
        with patch("app.api.v1.investigations.build_investigation_graph", return_value=fake_graph):
            not_found = client.post(
                "/api/v1/investigations/preview",
                json={"exception_id": str(exc_id)},
            )
        assert not_found.status_code == 404
    finally:
        app.dependency_overrides.clear()
