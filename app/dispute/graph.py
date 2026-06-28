"""
LangGraph dispute resolution pipeline.

Node order (happy path):
    input_guard → extract_identifier → build_case → summarize → audit → END

On any failure the failing node sets state["status"] to an error value and the
conditional edge routes directly to audit → END.
"""

from langgraph.graph import StateGraph, END

from app.core import config  # noqa: F401 — loads .env on import

from app.dispute.state import DisputeState
from app.dispute.identifier_extractor import extract_identifier
from app.dispute.case_builder import build_case, CaseNotFoundError
from app.dispute.summarizer import summarize_dispute
from app.pipeline.input_guard import guard_input
from app.pipeline.exceptions import GuardError, ExecutionError
from app.audit.logger import log_query


# ── Nodes ─────────────────────────────────────────────────────────────────────


def input_guard_node(state: DisputeState) -> DisputeState:
    try:
        guard_input(state["raw_input"])
        return {}
    except GuardError as e:
        return {"status": "guard_blocked", "error_reason": e.reason}


def extract_identifier_node(state: DisputeState) -> DisputeState:
    try:
        order_id, method = extract_identifier(state["raw_input"])

        if order_id is not None:
            return {"order_id": order_id, "extraction_method": method}

        return {
            "status": "extraction_failed",
            "error_reason": (
                "No order ID found in your message. "
                "Please provide the order number (e.g. '42' or 'order #42')."
            ),
        }

    except ExecutionError as e:
        return {"status": "extraction_failed", "error_reason": str(e)}


def build_case_node(state: DisputeState) -> DisputeState:
    try:
        case_file = build_case(state["order_id"])
        return {"case_file": case_file}
    except CaseNotFoundError as e:
        return {"status": "not_found", "error_reason": str(e)}
    except ExecutionError as e:
        return {"status": "case_build_failed", "error_reason": str(e)}


def summarize_node(state: DisputeState) -> DisputeState:
    try:
        summary, draft = summarize_dispute(
            raw_input=state["raw_input"],
            case_file=state["case_file"],
        )
        return {"case_summary": summary, "response_draft": draft, "status": "success"}
    except Exception as e:
        return {"status": "case_build_failed", "error_reason": str(e)}


def audit_node(state: DisputeState) -> DisputeState:
    log_query(
        user_input=state["raw_input"],
        status=state.get("status", "success"),
        generated_sql=None,
        error_reason=state.get("error_reason"),
        row_count=1 if state.get("case_file") else 0,
    )
    return {}


# ── Conditional routing ───────────────────────────────────────────────────────

_ERROR_STATUSES = {
    "guard_blocked",
    "extraction_failed",
    "not_found",
    "case_build_failed",
}


def _route_or_continue(next_node: str):
    def _route(state: DisputeState) -> str:
        if state.get("status") in _ERROR_STATUSES:
            return "audit"
        return next_node

    return _route


# ── Build graph ───────────────────────────────────────────────────────────────


def build_dispute_graph() -> StateGraph:
    g = StateGraph(DisputeState)

    g.add_node("input_guard", input_guard_node)
    g.add_node("extract_identifier", extract_identifier_node)
    g.add_node("build_case", build_case_node)
    g.add_node("summarize", summarize_node)
    g.add_node("audit", audit_node)

    g.set_entry_point("input_guard")

    g.add_conditional_edges("input_guard", _route_or_continue("extract_identifier"))
    g.add_conditional_edges("extract_identifier", _route_or_continue("build_case"))
    g.add_conditional_edges("build_case", _route_or_continue("summarize"))
    g.add_conditional_edges("summarize", _route_or_continue("audit"))
    g.add_edge("audit", END)

    return g


dispute_graph = build_dispute_graph().compile()
