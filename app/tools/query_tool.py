"""
Query tool — wraps the NL-to-SQL graph as a Tool for agents.

Contains no business logic: it invokes the same compiled `graph` that the
`POST /query` route uses, then adapts the resulting state into a ToolResult.
"""

from typing import Any

from app.core.interfaces import Tool, ToolResult
from app.graph import graph


class QueryTool(Tool):
    name = "query"
    description = (
        "Answer an analytical question about delivery operations by generating "
        "and running a read-only SQL SELECT against the logistics database. "
        "Returns result rows plus a business-language analysis. Use for ad-hoc "
        "questions about orders, deliveries, riders, routes, financials, incidents."
    )
    input_schema = {
        "question": "A single natural-language analytical question to answer."
    }

    def run(self, **kwargs: Any) -> ToolResult:
        question = kwargs.get("question")
        if not question:
            return ToolResult(ok=False, error="`question` is required.")

        history = kwargs.get("conversation_history") or []

        state = graph.invoke(
            {"question": question, "conversation_history": history}
        )

        status = state.get("status", "success")
        meta = {
            "status": status,
            "sql": state.get("validated_sql") or state.get("generated_sql"),
            "row_count": len(state.get("scrubbed_results", [])),
        }

        if status != "success":
            return ToolResult(
                ok=False,
                error=state.get("error_reason", status),
                meta=meta,
            )

        return ToolResult(
            ok=True,
            data={
                "rows": state.get("scrubbed_results", []),
                "analysis": state.get("analysis"),
            },
            meta=meta,
        )
