import uuid
from typing import Any

from pydantic import BaseModel, Field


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
