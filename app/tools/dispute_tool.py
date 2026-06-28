"""
Dispute tool — wraps the dispute resolver graph as a Tool for agents.

Contains no business logic: it invokes the same compiled `dispute_graph` that
the `POST /dispute` route uses, then adapts the resulting state into a ToolResult.
"""

from typing import Any

from app.core.interfaces import Tool, ToolResult
from app.dispute.graph import dispute_graph


class DisputeTool(Tool):
    name = "dispute"
    description = (
        "Build a customer dispute case for a specific order. Accepts an order ID "
        "or a free-text complaint, gathers the order, deliveries, incidents and "
        "financials, and returns an internal case summary plus a customer-facing "
        "response draft. Use when investigating a complaint about one order."
    )
    input_schema = {
        "text": "An order ID, '#NNN', or a free-text customer complaint."
    }

    def run(self, **kwargs: Any) -> ToolResult:
        text = kwargs.get("text")
        if not text:
            return ToolResult(ok=False, error="`text` is required.")

        state = dispute_graph.invoke({"raw_input": text})

        status = state.get("status", "success")
        meta = {"status": status, "order_id": state.get("order_id")}

        if status != "success":
            return ToolResult(
                ok=False,
                error=state.get("error_reason", status),
                meta=meta,
            )

        return ToolResult(
            ok=True,
            data={
                "order_id": state.get("order_id"),
                "case_summary": state.get("case_summary"),
                "response_draft": state.get("response_draft"),
            },
            meta=meta,
        )
