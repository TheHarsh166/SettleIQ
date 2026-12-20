import json
import logging
import time
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_google_genai import ChatGoogleGenerativeAI
from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.agents.investigation.graph import build_investigation_graph
from app.core.config import settings
from app.models.exception import Exception as ReconException
from app.models.investigation import InvestigationRun
from app.schemas.investigation import InvestigationReport, ReportSourceReference

logger = logging.getLogger(__name__)

REPORT_SYSTEM_PROMPT = """You are SettleIQ's Investigation Report Formatter.
Convert the collected investigation evidence and preliminary findings into a structured InvestigationReport.

STRICT RULES:
1. Separate observed facts (supporting_evidence) from hypotheses (possible_root_cause).
2. Never present a hypothesis as a confirmed root cause; use cautious language ("Possible...", "Evidence suggests...").
3. Never invent transactions, amounts, settlement dates, or policy rules not present in the evidence.
4. Preserve exact policy document names and page numbers in source_references.
5. If evidence is missing or conflicting, list it in missing_or_conflicting_evidence and set insufficient_evidence=true with a lower confidence_score (<= 0.5).
6. Confidence score must be between 0.0 and 1.0."""


class InvestigationNotFoundError(Exception):
    """Raised when an exception or investigation run is not found."""


class InvestigationConflictError(Exception):
    """Raised on duplicate in-flight investigation or immutable review conflict."""


class InvestigationExecutionError(Exception):
    """Raised when investigation execution, report generation, or persistence fails."""

    def __init__(self, message: str, status_code: int = 502) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _classify_error_status(error_msg: str | None) -> int:
    upper = (error_msg or "").upper()
    if "429" in upper or "QUOTA" in upper or "RESOURCE_EXHAUSTED" in upper:
        return 429
    if "TIMEOUT" in upper or "DEADLINE_EXCEEDED" in upper:
        return 504
    return 502


def _generate_structured_report(
    final_state: dict[str, Any],
    *,
    report_llm: Any | None = None,
) -> tuple[InvestigationReport, int, int]:
    """Generate and validate an InvestigationReport from LangGraph final_state."""
    exception_id = str(final_state.get("exception_id", ""))
    collected_evidence = final_state.get("collected_evidence", {})
    policy_refs = final_state.get("policy_references", [])
    preliminary_findings = final_state.get("preliminary_findings") or ""

    llm = report_llm or ChatGoogleGenerativeAI(
        model=settings.GEMINI_LLM_MODEL,
        google_api_key=settings.GEMINI_API_KEY,
        temperature=0.0,
        timeout=settings.GEMINI_TIMEOUT_SECONDS,
        max_retries=1,
    )
    structured_llm = llm.with_structured_output(InvestigationReport)

    prompt = (
        f"Exception ID: {exception_id}\n"
        f"Preliminary Findings: {preliminary_findings}\n"
        f"Collected Evidence (JSON): {json.dumps(collected_evidence, default=str)}\n"
        f"Policy References (JSON): {json.dumps(policy_refs, default=str)}\n"
    )
    try:
        raw_report = structured_llm.invoke(
            [
                SystemMessage(content=REPORT_SYSTEM_PROMPT),
                HumanMessage(content=prompt),
            ]
        )
        if isinstance(raw_report, InvestigationReport):
            report = raw_report
        elif isinstance(raw_report, dict):
            report = InvestigationReport.model_validate(raw_report)
        else:
            raise InvestigationExecutionError(
                "Malformed structured report returned by model.", status_code=502
            )
    except InvestigationExecutionError:
        raise
    except ValidationError as exc:
        raise InvestigationExecutionError(
            f"Structured report failed validation: {exc.error_count()} errors.",
            status_code=502,
        ) from exc
    except Exception as exc:
        logger.warning("Structured report generation failed: %s", type(exc).__name__)
        raise InvestigationExecutionError(
            f"Failed to generate structured report: {type(exc).__name__}",
            status_code=_classify_error_status(str(exc)),
        ) from exc

    # Ensure policy citations from RAG are preserved even if the model omitted them
    if policy_refs and not report.source_references:
        report.source_references = [
            ReportSourceReference(
                document_id=ref.get("document_id"),
                document_name=ref.get("document_name") or "Unknown Policy",
                page_number=ref.get("page_number"),
                similarity_score=ref.get("similarity_score"),
            )
            for ref in policy_refs
        ]

    return report, 0, 0


def run_investigation(
    db: Session,
    *,
    exception_id: uuid.UUID,
    investigation_question: str | None = None,
    llm: Any | None = None,
    report_llm: Any | None = None,
) -> InvestigationRun:
    """Execute the full auditable investigation lifecycle and persist the report."""
    exc_obj = db.get(ReconException, exception_id)
    if exc_obj is None:
        raise InvestigationNotFoundError(f"Exception {exception_id} not found.")

    in_flight = db.scalar(
        select(InvestigationRun).where(
            InvestigationRun.exception_id == exception_id,
            InvestigationRun.status == "RUNNING",
        )
    )
    if in_flight is not None:
        raise InvestigationConflictError(
            f"An investigation is already RUNNING for exception {exception_id} "
            f"(run_id={in_flight.id})."
        )

    run = InvestigationRun(
        exception_id=exception_id,
        status="RUNNING",
        model_name=settings.GEMINI_LLM_MODEL,
        review_status="PENDING",
        evidence={},
    )
    db.add(run)
    db.commit()
    db.refresh(run)

    start_perf = time.perf_counter()

    try:
        graph = build_investigation_graph(db, llm=llm)
        final_state = graph.invoke(
            {
                "exception_id": str(exception_id),
                "investigation_question": (investigation_question or "").strip(),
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

        if final_state.get("status") == "FAILED":
            err_msg = final_state.get("error") or "Investigation workflow failed."
            raise InvestigationExecutionError(
                err_msg, status_code=_classify_error_status(err_msg)
            )

        report, extra_in_tok, extra_out_tok = _generate_structured_report(
            final_state, report_llm=report_llm
        )
        duration_ms = max(0, int((time.perf_counter() - start_perf) * 1000))

        run.status = "COMPLETED"
        run.root_cause = report.possible_root_cause
        run.recommendation = "\n".join(report.recommended_next_actions)
        run.confidence = Decimal(str(round(report.confidence_score, 4)))
        run.evidence = final_state.get("collected_evidence", {})
        run.structured_report = report.model_dump(mode="json")
        run.input_tokens = int(final_state.get("input_tokens", 0)) + extra_in_tok
        run.output_tokens = int(final_state.get("output_tokens", 0)) + extra_out_tok
        run.duration_ms = duration_ms
        run.completed_at = _utc_now()
        run.error_message = final_state.get("error")
        db.commit()
        db.refresh(run)
        return run

    except InvestigationExecutionError as exc:
        db.rollback()
        _mark_run_failed(db, run.id, exc.message, start_perf)
        raise
    except SQLAlchemyError as exc:
        db.rollback()
        err = f"Database persistence failed: {type(exc).__name__}"
        _mark_run_failed(db, run.id, err, start_perf)
        raise InvestigationExecutionError(err, status_code=500) from exc
    except Exception as exc:
        db.rollback()
        err = f"Unexpected investigation error: {type(exc).__name__}"
        _mark_run_failed(db, run.id, err, start_perf)
        raise InvestigationExecutionError(err, status_code=500) from exc


def _mark_run_failed(
    db: Session,
    run_id: uuid.UUID,
    error_message: str,
    start_perf: float,
) -> None:
    """Safely transition a RUNNING investigation to FAILED so it never hangs."""
    try:
        run = db.get(InvestigationRun, run_id)
        if run is not None:
            run.status = "FAILED"
            run.error_message = error_message[:1000]
            run.duration_ms = max(0, int((time.perf_counter() - start_perf) * 1000))
            run.completed_at = _utc_now()
            db.commit()
    except SQLAlchemyError:
        db.rollback()


def list_investigations(
    db: Session,
    *,
    status: str | None = None,
    review_status: str | None = None,
    exception_id: uuid.UUID | None = None,
    offset: int = 0,
    limit: int = 20,
) -> tuple[list[InvestigationRun], int]:
    stmt = select(InvestigationRun)
    count_stmt = select(func.count()).select_from(InvestigationRun)

    if status:
        stmt = stmt.where(InvestigationRun.status == status)
        count_stmt = count_stmt.where(InvestigationRun.status == status)
    if review_status:
        stmt = stmt.where(InvestigationRun.review_status == review_status)
        count_stmt = count_stmt.where(InvestigationRun.review_status == review_status)
    if exception_id:
        stmt = stmt.where(InvestigationRun.exception_id == exception_id)
        count_stmt = count_stmt.where(InvestigationRun.exception_id == exception_id)

    total = db.scalar(count_stmt) or 0
    items = list(
        db.scalars(
            stmt.order_by(InvestigationRun.started_at.desc())
            .offset(offset)
            .limit(min(limit, 100))
        ).all()
    )
    return items, total


def get_investigation_by_id(
    db: Session,
    investigation_id: uuid.UUID,
) -> InvestigationRun | None:
    return db.get(InvestigationRun, investigation_id)


def list_exception_investigations(
    db: Session,
    exception_id: uuid.UUID,
) -> list[InvestigationRun] | None:
    exc_obj = db.get(ReconException, exception_id)
    if exc_obj is None:
        return None
    return list(
        db.scalars(
            select(InvestigationRun)
            .where(InvestigationRun.exception_id == exception_id)
            .order_by(InvestigationRun.started_at.desc())
        ).all()
    )


def review_investigation(
    db: Session,
    *,
    investigation_id: uuid.UUID,
    review_status: str,
    reviewer_id: str,
    review_notes: str | None = None,
) -> InvestigationRun:
    """Record an immutable human review decision without executing operational actions."""
    run = db.get(InvestigationRun, investigation_id)
    if run is None:
        raise InvestigationNotFoundError(f"Investigation {investigation_id} not found.")

    if run.status != "COMPLETED":
        raise InvestigationConflictError(
            f"Only COMPLETED investigations can be reviewed (current status={run.status})."
        )

    if run.review_status != "PENDING":
        raise InvestigationConflictError(
            f"Investigation {investigation_id} already has an immutable review decision "
            f"({run.review_status})."
        )

    run.review_status = review_status
    run.reviewed_by = reviewer_id
    run.review_notes = review_notes
    run.reviewed_at = _utc_now()
    db.commit()
    db.refresh(run)
    return run
