import uuid
from datetime import datetime, timezone
from decimal import Decimal
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage
from sqlalchemy.exc import OperationalError

from app.db.session import get_db
from app.main import app
from app.models.exception import Exception as ReconException
from app.models.investigation import InvestigationRun
from app.schemas.investigation import InvestigationReport, ReportSourceReference
from app.services.investigation_service import (
    InvestigationConflictError,
    InvestigationExecutionError,
    InvestigationNotFoundError,
    review_investigation,
    run_investigation,
)


class FakeReportLLM:
    def __init__(self, output) -> None:
        self._output = output

    def with_structured_output(self, schema):
        return self

    def invoke(self, messages):
        if isinstance(self._output, Exception):
            raise self._output
        return self._output


class FakeAgentLLM:
    def __init__(self, message: AIMessage | Exception) -> None:
        self._message = message

    def bind_tools(self, tools):
        return self

    def invoke(self, messages):
        if isinstance(self._message, Exception):
            raise self._message
        return self._message


def _make_exc(exc_id: uuid.UUID) -> ReconException:
    return ReconException(
        id=exc_id,
        fingerprint="fp-m2",
        exception_type="MISSING_SETTLEMENT",
        severity="HIGH",
        status="OPEN",
        description="Missing settlement record for ORD-2001.",
        created_at=datetime.now(timezone.utc),
    )


def _make_run(exc_id: uuid.UUID, status: str = "COMPLETED", review_status: str = "PENDING") -> InvestigationRun:
    return InvestigationRun(
        id=uuid.uuid4(),
        exception_id=exc_id,
        status=status,
        root_cause="Possible delayed settlement batch.",
        recommendation="Wait for T+2 settlement cycle.",
        confidence=Decimal("0.8200"),
        evidence={"exception": {"exception_id": str(exc_id)}},
        structured_report={"exception_id": str(exc_id)},
        model_name="gemini-2.5-flash",
        input_tokens=120,
        output_tokens=60,
        duration_ms=420,
        review_status=review_status,
        started_at=datetime.now(timezone.utc),
        completed_at=datetime.now(timezone.utc) if status != "RUNNING" else None,
    )


def test_run_investigation_lifecycle_persists_completed_report() -> None:
    exc_id = uuid.uuid4()
    exc_obj = _make_exc(exc_id)
    mock_db = MagicMock()
    mock_db.get.return_value = exc_obj
    mock_db.scalar.return_value = None  # no RUNNING in-flight investigation

    report = InvestigationReport(
        exception_id=str(exc_id),
        investigation_summary="Checked payment and settlement evidence.",
        possible_root_cause="Possible T+2 settlement batch delay.",
        supporting_evidence=["Exception is MISSING_SETTLEMENT for ORD-2001."],
        missing_or_conflicting_evidence=["Settlement record not yet received."],
        recommended_next_actions=["Verify next T+2 settlement batch."],
        confidence_score=0.78,
        source_references=[
            ReportSourceReference(document_name="Settlement Policy.pdf", page_number=4)
        ],
        limitations=["Read-only investigation; no live bank feed access."],
        insufficient_evidence=False,
    )

    agent_msg = AIMessage(
        content="Possible T+2 settlement delay.",
        usage_metadata={"input_tokens": 100, "output_tokens": 50, "total_tokens": 150},
    )

    run = run_investigation(
        mock_db,
        exception_id=exc_id,
        llm=FakeAgentLLM(agent_msg),
        report_llm=FakeReportLLM(report),
    )

    assert run.status == "COMPLETED"
    assert run.review_status == "PENDING"
    assert run.confidence == Decimal("0.78")
    assert run.input_tokens == 100
    assert run.output_tokens == 50
    assert run.structured_report["possible_root_cause"] == report.possible_root_cause
    assert mock_db.commit.call_count >= 2


def test_run_investigation_blocks_duplicate_in_flight_request() -> None:
    exc_id = uuid.uuid4()
    mock_db = MagicMock()
    mock_db.get.return_value = _make_exc(exc_id)
    mock_db.scalar.return_value = _make_run(exc_id, status="RUNNING")

    with pytest.raises(InvestigationConflictError):
        run_investigation(mock_db, exception_id=exc_id)


def test_run_investigation_marks_failed_on_gemini_error() -> None:
    exc_id = uuid.uuid4()
    mock_db = MagicMock()
    running_run = _make_run(exc_id, status="RUNNING")

    def _get_side_effect(model, key):
        if model is ReconException:
            return _make_exc(exc_id)
        if model is InvestigationRun:
            return running_run
        return None

    mock_db.get.side_effect = _get_side_effect
    mock_db.scalar.return_value = None

    with pytest.raises(InvestigationExecutionError) as exc_info:
        run_investigation(
            mock_db,
            exception_id=exc_id,
            llm=FakeAgentLLM(RuntimeError("429 RESOURCE_EXHAUSTED")),
        )

    assert exc_info.value.status_code == 429
    assert running_run.status == "FAILED"
    assert running_run.completed_at is not None


def test_run_investigation_handles_malformed_structured_output() -> None:
    exc_id = uuid.uuid4()
    mock_db = MagicMock()
    running_run = _make_run(exc_id, status="RUNNING")

    mock_db.get.side_effect = lambda m, k: _make_exc(exc_id) if m is ReconException else running_run
    mock_db.scalar.return_value = None

    with pytest.raises(InvestigationExecutionError) as exc_info:
        run_investigation(
            mock_db,
            exception_id=exc_id,
            llm=FakeAgentLLM(AIMessage(content="Summary")),
            report_llm=FakeReportLLM("not-a-dict-or-report"),
        )

    assert exc_info.value.status_code == 502
    assert running_run.status == "FAILED"


def test_run_investigation_handles_db_persistence_failure() -> None:
    exc_id = uuid.uuid4()
    mock_db = MagicMock()
    running_run = _make_run(exc_id, status="RUNNING")
    mock_db.get.side_effect = lambda m, k: _make_exc(exc_id) if m is ReconException else running_run
    mock_db.scalar.return_value = None
    # First commit (RUNNING) succeeds, second commit (COMPLETED) fails
    mock_db.commit.side_effect = [None, OperationalError("COMMIT", {}, Exception("disk full")), None]

    report = InvestigationReport(
        exception_id=str(exc_id),
        investigation_summary="Summary",
        possible_root_cause="Unknown",
        confidence_score=0.4,
        insufficient_evidence=True,
    )

    with pytest.raises(InvestigationExecutionError) as exc_info:
        run_investigation(
            mock_db,
            exception_id=exc_id,
            llm=FakeAgentLLM(AIMessage(content="Summary")),
            report_llm=FakeReportLLM(report),
        )

    assert exc_info.value.status_code == 500
    assert running_run.status == "FAILED"


def test_review_workflow_is_immutable_and_read_only() -> None:
    exc_id = uuid.uuid4()
    run = _make_run(exc_id, status="COMPLETED", review_status="PENDING")
    mock_db = MagicMock()
    mock_db.get.return_value = run

    reviewed = review_investigation(
        mock_db,
        investigation_id=run.id,
        review_status="ACCEPTED",
        reviewer_id="ops-alice",
        review_notes="Confirmed T+2 delay.",
    )
    assert reviewed.review_status == "ACCEPTED"
    assert reviewed.reviewed_by == "ops-alice"
    assert reviewed.reviewed_at is not None

    # Second review attempt must be rejected (immutable)
    with pytest.raises(InvestigationConflictError):
        review_investigation(
            mock_db,
            investigation_id=run.id,
            review_status="REJECTED",
            reviewer_id="ops-bob",
        )


def test_investigation_api_endpoints_and_exception_history() -> None:
    exc_id = uuid.uuid4()
    run = _make_run(exc_id, status="COMPLETED", review_status="PENDING")
    mock_db = MagicMock()

    def _override_get_db():
        yield mock_db

    app.dependency_overrides[get_db] = _override_get_db
    client = TestClient(app)

    try:
        with patch("app.api.v1.investigations.investigation_service.run_investigation", return_value=run):
            create_resp = client.post(
                "/api/v1/investigations",
                json={"exception_id": str(exc_id), "investigation_question": "Why missing?"},
            )
        assert create_resp.status_code == 201
        assert create_resp.json()["status"] == "COMPLETED"

        with patch(
            "app.api.v1.investigations.investigation_service.list_investigations",
            return_value=([run], 1),
        ):
            list_resp = client.get("/api/v1/investigations")
        assert list_resp.status_code == 200
        assert list_resp.json()["total"] == 1

        with patch(
            "app.api.v1.investigations.investigation_service.get_investigation_by_id",
            return_value=run,
        ):
            get_resp = client.get(f"/api/v1/investigations/{run.id}")
        assert get_resp.status_code == 200

        with patch(
            "app.api.v1.exceptions.investigation_service.list_exception_investigations",
            return_value=[run],
        ):
            hist_resp = client.get(f"/api/v1/exceptions/{exc_id}/investigations")
        assert hist_resp.status_code == 200
        assert len(hist_resp.json()) == 1

        reviewed_run = _make_run(exc_id, status="COMPLETED", review_status="REJECTED")
        reviewed_run.id = run.id
        reviewed_run.reviewed_by = "ops-alice"
        with patch(
            "app.api.v1.investigations.investigation_service.review_investigation",
            return_value=reviewed_run,
        ):
            rev_resp = client.patch(
                f"/api/v1/investigations/{run.id}/review",
                headers={"X-Operator-Id": "ops-alice"},
                json={"review_status": "REJECTED", "review_notes": "Insufficient proof."},
            )
        assert rev_resp.status_code == 200
        assert rev_resp.json()["review_status"] == "REJECTED"
    finally:
        app.dependency_overrides.clear()
