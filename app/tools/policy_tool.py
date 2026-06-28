"""
Policy tool — wraps policy-document RAG as a Tool for agents.

Contains no business logic: it calls the policy retriever and adapts the result
into a ToolResult. Use to ground decisions (refunds, escalations, SLA breaches)
in company policy rather than guessing.
"""

from typing import Any

from app.core.interfaces import Tool, ToolResult
from app.policy.retriever import retrieve_relevant_policies


class PolicyTool(Tool):
    name = "policy"
    description = (
        "Look up relevant company policies and standard operating procedures "
        "(refunds, COD handling, delivery SLA, escalation rules, returns). Use to "
        "check what policy says before recommending an action or judging compliance."
    )
    input_schema = {
        "query": "A description of the situation or question to find policy for."
    }

    def run(self, **kwargs: Any) -> ToolResult:
        query = kwargs.get("query")
        if not query:
            return ToolResult(ok=False, error="`query` is required.")

        try:
            policies = retrieve_relevant_policies(query)
        except Exception as e:  # noqa: BLE001 — surface infra failure as ToolResult
            return ToolResult(ok=False, error=str(e))

        return ToolResult(
            ok=True,
            data={"policies": policies},
            meta={"count": len(policies)},
        )
