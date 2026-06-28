"""
LangGraph pipeline graph for the NL-to-SQL system.

Node order (happy path):
    input_guard → schema_retrieval → sql_generation → sql_validation
        → db_execution → output_scrubber → result_analyzer → audit → END

On any failure, the failing node sets state["status"] to an error value
and the conditional edge routes directly to audit → END.
"""

from app.core import config  # noqa: F401 — loads .env on import

from langgraph.graph import StateGraph, END

from app.state import PipelineState
from app.pipeline.input_guard import guard_input
from app.pipeline.schema_retriever import retrieve_relevant_schema
from app.pipeline.sql_generator import generate_sql
from app.pipeline.sql_validator import validate_sql
from app.pipeline.db_executor import execute_sql
from app.pipeline.output_scrubber import scrub
from app.pipeline.result_analyzer import analyze_results
from app.pipeline.exceptions import GuardError, ValidationError, ExecutionError
from app.audit.logger import log_query


# ── Nodes ─────────────────────────────────────────────────────────────────────


def input_guard_node(state: PipelineState) -> PipelineState:
    try:
        guard_input(state["question"])
        return {}
    except GuardError as e:
        return {"status": "guard_blocked", "error_reason": e.reason}


def schema_retrieval_node(state: PipelineState) -> PipelineState:
    schema_context = retrieve_relevant_schema(state["question"])
    return {"schema_context": schema_context}


def sql_generation_node(state: PipelineState) -> PipelineState:
    try:
        sql = generate_sql(
            state["question"],
            state["schema_context"],
            state.get("conversation_history"),
        )
        return {"generated_sql": sql}
    except ValueError as e:
        return {"status": "validation_failed", "error_reason": str(e)}


def sql_validation_node(state: PipelineState) -> PipelineState:
    try:
        safe_sql = validate_sql(state["generated_sql"])
        return {"validated_sql": safe_sql}
    except ValidationError as e:
        return {"status": "validation_failed", "error_reason": e.reason}


def db_execution_node(state: PipelineState) -> PipelineState:
    try:
        rows = execute_sql(state["validated_sql"])
        return {"results": rows}
    except ExecutionError as e:
        return {"status": "execution_failed", "error_reason": e.reason}


def output_scrubber_node(state: PipelineState) -> PipelineState:
    scrubbed = scrub(state.get("results", []))
    return {"scrubbed_results": scrubbed, "status": "success"}


def result_analyzer_node(state: PipelineState) -> PipelineState:
    analysis = analyze_results(
        question=state["question"],
        sql=state.get("validated_sql", ""),
        rows=state.get("scrubbed_results", []),
    )
    return {"analysis": analysis}


def audit_node(state: PipelineState) -> PipelineState:
    log_query(
        user_input=state["question"],
        status=state.get("status", "success"),
        generated_sql=state.get("generated_sql"),
        error_reason=state.get("error_reason"),
        row_count=len(state.get("scrubbed_results", [])),
    )
    return {}


# ── Conditional routing ───────────────────────────────────────────────────────


def _route_or_continue(next_node: str):
    """Return a routing function: go to next_node unless an error status is set."""

    def _route(state: PipelineState) -> str:
        if state.get("status") and state["status"] != "success":
            return "audit"
        return next_node

    return _route


# ── Build graph ───────────────────────────────────────────────────────────────


def build_graph() -> StateGraph:
    g = StateGraph(PipelineState)

    g.add_node("input_guard", input_guard_node)
    g.add_node("schema_retrieval", schema_retrieval_node)
    g.add_node("sql_generation", sql_generation_node)
    g.add_node("sql_validation", sql_validation_node)
    g.add_node("db_execution", db_execution_node)
    g.add_node("output_scrubber", output_scrubber_node)
    g.add_node("result_analyzer", result_analyzer_node)
    g.add_node("audit", audit_node)

    g.set_entry_point("input_guard")

    g.add_conditional_edges("input_guard", _route_or_continue("schema_retrieval"))
    g.add_conditional_edges("schema_retrieval", _route_or_continue("sql_generation"))
    g.add_conditional_edges("sql_generation", _route_or_continue("sql_validation"))
    g.add_conditional_edges("sql_validation", _route_or_continue("db_execution"))
    g.add_conditional_edges("db_execution", _route_or_continue("output_scrubber"))
    g.add_conditional_edges("output_scrubber", _route_or_continue("result_analyzer"))
    g.add_conditional_edges("result_analyzer", _route_or_continue("audit"))
    g.add_edge("audit", END)

    return g


graph = build_graph().compile()
