import json
import logging
import uuid
from typing import Any

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.graph import END, START, StateGraph
from langgraph.prebuilt import ToolNode
from sqlalchemy.orm import Session

from app.agents.investigation.state import InvestigationState
from app.agents.investigation.tools import create_investigation_tools
from app.core.config import settings
from app.models.exception import Exception as ReconException

logger = logging.getLogger(__name__)

INVESTIGATION_SYSTEM_PROMPT = """You are SettleIQ's AI Payment Investigation Assistant.
Your job is to investigate a payment reconciliation exception using ONLY the provided read-only tools.

RULES:
1. Select only the tools relevant to the exception type and question (do not call every tool unnecessarily).
2. You are strictly read-only. Never attempt or suggest modifying payments, settlements, or exception statuses autonomously.
3. Base your preliminary findings strictly on tool outputs. Do not invent amounts, IDs, or policy rules.
4. If evidence is missing or incomplete, state clearly what is missing.
5. When you have enough evidence, stop calling tools and provide a concise summary of your preliminary findings."""

_TOOL_EVIDENCE_KEYS: dict[str, str] = {
    "get_exception_details": "exception",
    "get_payment_details": "payment",
    "get_gateway_transactions": "gateway_transactions",
    "get_settlement_records": "settlement_records",
    "get_reconciliation_evidence": "reconciliation",
    "search_payment_policies": "policies",
}


def build_investigation_llm() -> ChatGoogleGenerativeAI:
    """Create the configured Gemini chat model for tool-calling investigation."""
    return ChatGoogleGenerativeAI(
        model=settings.GEMINI_LLM_MODEL,
        google_api_key=settings.GEMINI_API_KEY,
        temperature=0.1,
        timeout=settings.GEMINI_TIMEOUT_SECONDS,
        max_retries=1,
    )


def _safe_parse_json(content: Any) -> Any:
    if isinstance(content, (dict, list)):
        return content
    if isinstance(content, str):
        try:
            return json.loads(content)
        except json.JSONDecodeError:
            return {"raw": content}
    return {"raw": str(content)}


def build_investigation_graph(
    db: Session,
    *,
    llm: Any | None = None,
    max_steps: int | None = None,
    max_tool_calls: int | None = None,
):
    """Compile and return the LangGraph investigation workflow."""
    tools = create_investigation_tools(db)
    tool_node = ToolNode(tools)
    effective_max_steps = max_steps or settings.INVESTIGATION_MAX_STEPS
    effective_max_tools = max_tool_calls or settings.INVESTIGATION_MAX_TOOL_CALLS

    active_llm = llm if llm is not None else build_investigation_llm()
    llm_with_tools = active_llm.bind_tools(tools)

    def initialize_investigation(state: InvestigationState) -> dict[str, Any]:
        raw_id = str(state.get("exception_id", "")).strip()
        try:
            parsed_id = uuid.UUID(raw_id)
        except ValueError:
            return {
                "status": "FAILED",
                "error": f"Invalid exception_id UUID: '{raw_id}'.",
            }

        exc_obj = db.get(ReconException, parsed_id)
        if exc_obj is None:
            return {
                "status": "FAILED",
                "error": f"Exception {raw_id} not found.",
            }

        exc_details = {
            "exception_id": str(exc_obj.id),
            "exception_type": exc_obj.exception_type,
            "severity": exc_obj.severity,
            "status": exc_obj.status,
            "description": exc_obj.description,
        }
        question = (state.get("investigation_question") or "").strip()
        if not question:
            question = (
                f"Investigate exception {exc_obj.id} ({exc_obj.exception_type}, "
                f"severity={exc_obj.severity}): {exc_obj.description}"
            )

        user_msg = (
            f"Investigate the following payment exception:\n"
            f"- Exception ID: {exc_obj.id}\n"
            f"- Type: {exc_obj.exception_type}\n"
            f"- Severity: {exc_obj.severity}\n"
            f"- Status: {exc_obj.status}\n"
            f"- Description: {exc_obj.description}\n"
            f"- Question: {question}\n\n"
            "Use the read-only tools as needed to gather evidence, then summarize your preliminary findings."
        )
        return {
            "exception_details": exc_details,
            "collected_evidence": {"exception": exc_details},
            "investigation_question": question,
            "status": "INVESTIGATING",
            "step_count": 0,
            "tool_call_count": 0,
            "input_tokens": 0,
            "output_tokens": 0,
            "messages": [
                SystemMessage(content=INVESTIGATION_SYSTEM_PROMPT),
                HumanMessage(content=user_msg),
            ],
        }

    def agent_reason(state: InvestigationState) -> dict[str, Any]:
        step_count = state.get("step_count", 0)
        tool_call_count = state.get("tool_call_count", 0)

        if step_count >= effective_max_steps or tool_call_count >= effective_max_tools:
            return {
                "status": "STOPPED_LIMIT_REACHED",
                "error": "Maximum investigation execution limit reached.",
            }

        if llm is None and not settings.GEMINI_API_KEY:
            return {
                "status": "FAILED",
                "error": "GEMINI_API_KEY is not configured.",
            }

        try:
            response = llm_with_tools.invoke(state["messages"])
        except Exception as exc:
            logger.warning("Investigation LLM invocation failed: %s", type(exc).__name__)
            upper = str(exc).upper()
            if "429" in upper or "RESOURCE_EXHAUSTED" in upper or "QUOTA" in upper:
                err_detail = "LLM rate limit or quota exceeded (429)."
            elif "TIMEOUT" in upper or "DEADLINE_EXCEEDED" in upper:
                err_detail = "LLM request timeout."
            else:
                err_detail = f"LLM provider error: {type(exc).__name__}"
            return {
                "status": "FAILED",
                "error": err_detail,
            }

        next_step = step_count + 1
        usage = getattr(response, "usage_metadata", None) or {}
        in_tok = state.get("input_tokens", 0) + int(usage.get("input_tokens", 0) or 0)
        out_tok = state.get("output_tokens", 0) + int(usage.get("output_tokens", 0) or 0)
        tool_calls = getattr(response, "tool_calls", None) or []

        if tool_calls:
            if tool_call_count + len(tool_calls) > effective_max_tools:
                return {
                    "messages": [response],
                    "step_count": next_step,
                    "input_tokens": in_tok,
                    "output_tokens": out_tok,
                    "status": "STOPPED_LIMIT_REACHED",
                    "error": "Maximum tool call limit reached.",
                }

            seen_calls = {
                (h["tool_name"], json.dumps(h.get("args", {}), sort_keys=True))
                for h in state.get("tool_history", [])
            }
            for tc in tool_calls:
                sig = (tc.get("name"), json.dumps(tc.get("args", {}), sort_keys=True))
                if sig in seen_calls:
                    return {
                        "messages": [response],
                        "step_count": next_step,
                        "input_tokens": in_tok,
                        "output_tokens": out_tok,
                        "status": "STOPPED_LIMIT_REACHED",
                        "error": f"Prevented repeated tool loop on '{tc.get('name')}'.",
                    }

        return {
            "messages": [response],
            "step_count": next_step,
            "input_tokens": in_tok,
            "output_tokens": out_tok,
        }

    def execute_tools(state: InvestigationState) -> dict[str, Any]:
        last_msg = state["messages"][-1]
        requested_calls = getattr(last_msg, "tool_calls", None) or []
        args_by_id = {tc.get("id"): tc.get("args", {}) for tc in requested_calls}

        tool_result = tool_node.invoke({"messages": [last_msg]})
        tool_messages: list[ToolMessage] = tool_result.get("messages", [])

        evidence_updates: dict[str, Any] = {}
        history_entries: list[dict[str, Any]] = []
        policy_refs: list[dict[str, Any]] = []

        for tm in tool_messages:
            parsed = _safe_parse_json(tm.content)
            tool_name = tm.name or "unknown_tool"
            evidence_key = _TOOL_EVIDENCE_KEYS.get(tool_name, tool_name)
            evidence_updates[evidence_key] = parsed

            has_error = isinstance(parsed, dict) and "error" in parsed and not parsed.get("found")
            history_entries.append(
                {
                    "tool_name": tool_name,
                    "args": args_by_id.get(tm.tool_call_id, {}),
                    "status": "ERROR" if has_error else "OK",
                }
            )
            if tool_name == "search_payment_policies" and isinstance(parsed, dict):
                for chunk in parsed.get("chunks", []):
                    policy_refs.append(
                        {
                            "document_id": chunk.get("document_id"),
                            "document_name": chunk.get("document_name"),
                            "page_number": chunk.get("page_number"),
                            "similarity_score": chunk.get("similarity_score"),
                        }
                    )

        return {
            "messages": tool_messages,
            "collected_evidence": evidence_updates,
            "tool_history": history_entries,
            "policy_references": policy_refs,
            "tool_call_count": state.get("tool_call_count", 0) + len(tool_messages),
        }

    def finalize_investigation(state: InvestigationState) -> dict[str, Any]:
        status = state.get("status", "INVESTIGATING")
        findings: str | None = state.get("preliminary_findings")

        for msg in reversed(state.get("messages", [])):
            if isinstance(msg, AIMessage) and not getattr(msg, "tool_calls", None):
                text = (msg.content if isinstance(msg.content, str) else str(msg.content)).strip()
                if text:
                    findings = text
                    break

        if status == "INVESTIGATING":
            status = "COMPLETED"

        return {
            "status": status,
            "preliminary_findings": findings,
        }

    def route_after_init(state: InvestigationState) -> str:
        if state.get("status") == "FAILED":
            return END
        return "agent_reason"

    def route_after_reason(state: InvestigationState) -> str:
        if state.get("status") in ("FAILED", "STOPPED_LIMIT_REACHED"):
            return "finalize_investigation"
        last_msg = state["messages"][-1]
        if isinstance(last_msg, AIMessage) and getattr(last_msg, "tool_calls", None):
            return "execute_tools"
        return "finalize_investigation"

    graph = StateGraph(InvestigationState)
    graph.add_node("initialize_investigation", initialize_investigation)
    graph.add_node("agent_reason", agent_reason)
    graph.add_node("execute_tools", execute_tools)
    graph.add_node("finalize_investigation", finalize_investigation)

    graph.add_edge(START, "initialize_investigation")
    graph.add_conditional_edges(
        "initialize_investigation",
        route_after_init,
        {"agent_reason": "agent_reason", END: END},
    )
    graph.add_conditional_edges(
        "agent_reason",
        route_after_reason,
        {
            "execute_tools": "execute_tools",
            "finalize_investigation": "finalize_investigation",
        },
    )
    graph.add_edge("execute_tools", "agent_reason")
    graph.add_edge("finalize_investigation", END)

    return graph.compile()
