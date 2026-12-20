import operator
from typing import Annotated, Any, TypedDict

from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages


def _merge_dicts(left: dict[str, Any], right: dict[str, Any]) -> dict[str, Any]:
    """Merge evidence dictionaries without overwriting unrelated keys."""
    merged = dict(left or {})
    if right:
        merged.update(right)
    return merged


class InvestigationState(TypedDict):
    """Typed state for the LangGraph payment exception investigation workflow."""

    messages: Annotated[list[AnyMessage], add_messages]
    exception_id: str
    investigation_question: str
    exception_details: dict[str, Any]
    collected_evidence: Annotated[dict[str, Any], _merge_dicts]
    tool_history: Annotated[list[dict[str, Any]], operator.add]
    policy_references: Annotated[list[dict[str, Any]], operator.add]
    step_count: int
    tool_call_count: int
    input_tokens: int
    output_tokens: int
    status: str
    preliminary_findings: str | None
    error: str | None
