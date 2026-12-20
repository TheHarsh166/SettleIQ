import uuid

from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.agents.investigation.graph import build_investigation_graph
from app.db.session import get_db
from app.schemas.investigation import (
    InvestigationCreateRequest,
    InvestigationListResponse,
    InvestigationPreviewRequest,
    InvestigationPreviewResponse,
    InvestigationReviewRequest,
    InvestigationRunResponse,
    ToolExecutionSummaryItem,
)
from app.services import investigation_service
from app.services.investigation_service import (
    InvestigationConflictError,
    InvestigationExecutionError,
    InvestigationNotFoundError,
)

router = APIRouter(prefix="/investigations", tags=["investigations"])


def get_operator_identity(
    x_operator_id: str | None = Header(default=None, alias="X-Operator-Id"),
) -> str | None:
    """Placeholder operator identity hook.

    SettleIQ does not yet have JWT/OAuth2 operator authentication.
    Production deployments should replace this dependency with verified
    token-based operator authorization before allowing report reviews.
    """
    return x_operator_id.strip() if x_operator_id and x_operator_id.strip() else None


@router.post("/preview", response_model=InvestigationPreviewResponse)
def preview_investigation(
    payload: InvestigationPreviewRequest,
    db: Session = Depends(get_db),
) -> InvestigationPreviewResponse:
    """Run the LangGraph read-only investigation agent in preview mode (no persistence)."""
    graph = build_investigation_graph(db)
    final_state = graph.invoke(
        {
            "exception_id": str(payload.exception_id),
            "investigation_question": (payload.investigation_question or "").strip(),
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
    )

    if final_state.get("status") == "FAILED" and "not found" in (final_state.get("error") or "").lower():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=final_state.get("error"),
        )

    return InvestigationPreviewResponse(
        exception_id=payload.exception_id,
        investigation_status=final_state.get("status", "FAILED"),
        collected_evidence=final_state.get("collected_evidence", {}),
        tool_execution_summary=[
            ToolExecutionSummaryItem(**item)
            for item in final_state.get("tool_history", [])
        ],
        policy_references=final_state.get("policy_references", []),
        preliminary_findings=final_state.get("preliminary_findings"),
        error=final_state.get("error"),
    )


@router.post(
    "",
    response_model=InvestigationRunResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_investigation(
    payload: InvestigationCreateRequest,
    db: Session = Depends(get_db),
) -> InvestigationRunResponse:
    """Trigger a persistent, auditable AI investigation for an exception."""
    try:
        run = investigation_service.run_investigation(
            db,
            exception_id=payload.exception_id,
            investigation_question=payload.investigation_question,
        )
    except InvestigationNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)
        ) from exc
    except InvestigationConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail=str(exc)
        ) from exc
    except InvestigationExecutionError as exc:
        raise HTTPException(
            status_code=exc.status_code, detail=exc.message
        ) from exc
    return InvestigationRunResponse.model_validate(run)


@router.get("", response_model=InvestigationListResponse)
def list_investigations(
    status_filter: str | None = Query(default=None, alias="status"),
    review_status: str | None = Query(default=None),
    exception_id: uuid.UUID | None = Query(default=None),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> InvestigationListResponse:
    """List investigation runs with pagination and optional filters."""
    items, total = investigation_service.list_investigations(
        db,
        status=status_filter,
        review_status=review_status,
        exception_id=exception_id,
        offset=offset,
        limit=limit,
    )
    return InvestigationListResponse(
        items=[InvestigationRunResponse.model_validate(i) for i in items],
        total=total,
    )


@router.get("/{investigation_id}", response_model=InvestigationRunResponse)
def get_investigation(
    investigation_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> InvestigationRunResponse:
    """Retrieve a single investigation run and its structured report."""
    run = investigation_service.get_investigation_by_id(db, investigation_id)
    if run is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Investigation {investigation_id} not found.",
        )
    return InvestigationRunResponse.model_validate(run)


@router.patch("/{investigation_id}/review", response_model=InvestigationRunResponse)
def review_investigation(
    investigation_id: uuid.UUID,
    payload: InvestigationReviewRequest,
    operator_id: str | None = Depends(get_operator_identity),
    db: Session = Depends(get_db),
) -> InvestigationRunResponse:
    """Record an immutable human review decision (ACCEPTED/REJECTED) for a completed report."""
    reviewer = operator_id or (payload.reviewer_id.strip() if payload.reviewer_id else None)
    if not reviewer:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Operator identity is required via X-Operator-Id header or reviewer_id.",
        )
    try:
        run = investigation_service.review_investigation(
            db,
            investigation_id=investigation_id,
            review_status=payload.review_status,
            reviewer_id=reviewer,
            review_notes=payload.review_notes,
        )
    except InvestigationNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)
        ) from exc
    except InvestigationConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail=str(exc)
        ) from exc
    return InvestigationRunResponse.model_validate(run)
