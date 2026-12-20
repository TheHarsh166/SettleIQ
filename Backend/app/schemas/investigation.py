import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class InvestigationPreviewRequest(BaseModel):
    exception_id: uuid.UUID
    investigation_question: str | None = Field(default=None, max_length=2000)


class ToolExecutionSummaryItem(BaseModel):
    tool_name: str
    args: dict[str, Any] = Field(default_factory=dict)
    status: str


class InvestigationPreviewResponse(BaseModel):
    exception_id: uuid.UUID
    investigation_status: str
    collected_evidence: dict[str, Any]
    tool_execution_summary: list[ToolExecutionSummaryItem]
    policy_references: list[dict[str, Any]]
    preliminary_findings: str | None = None
    error: str | None = None


class ReportSourceReference(BaseModel):
    document_id: str | None = None
    document_name: str
    page_number: int | None = None
    similarity_score: float | None = None


class InvestigationReport(BaseModel):
    """Structured, evidence-grounded investigation report validated by Pydantic."""

    exception_id: str
    investigation_summary: str
    possible_root_cause: str
    supporting_evidence: list[str] = Field(default_factory=list)
    missing_or_conflicting_evidence: list[str] = Field(default_factory=list)
    recommended_next_actions: list[str] = Field(default_factory=list)
    confidence_score: float = Field(..., ge=0.0, le=1.0)
    source_references: list[ReportSourceReference] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    insufficient_evidence: bool = False


class InvestigationCreateRequest(BaseModel):
    exception_id: uuid.UUID
    investigation_question: str | None = Field(default=None, max_length=2000)


class InvestigationReviewRequest(BaseModel):
    review_status: Literal["ACCEPTED", "REJECTED"]
    reviewer_id: str | None = Field(default=None, max_length=128)
    review_notes: str | None = Field(default=None, max_length=2000)


class InvestigationRunResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    exception_id: uuid.UUID
    status: str
    root_cause: str | None = None
    recommendation: str | None = None
    confidence: Decimal | None = None
    evidence: dict[str, Any] = Field(default_factory=dict)
    structured_report: dict[str, Any] | None = None
    model_name: str | None = None
    input_tokens: int
    output_tokens: int
    duration_ms: int | None = None
    error_message: str | None = None
    review_status: str
    reviewed_by: str | None = None
    review_notes: str | None = None
    reviewed_at: datetime | None = None
    started_at: datetime
    completed_at: datetime | None = None


class InvestigationListResponse(BaseModel):
    items: list[InvestigationRunResponse]
    total: int
