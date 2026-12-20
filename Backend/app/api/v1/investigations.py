from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.agents.investigation.graph import build_investigation_graph
from app.db.session import get_db
from app.schemas.investigation import (
    InvestigationPreviewRequest,
    InvestigationPreviewResponse,
    ToolExecutionSummaryItem,
)

router = APIRouter(prefix="/investigations", tags=["investigations"])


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
