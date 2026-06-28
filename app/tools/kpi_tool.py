"""
KPI tool — wraps the fleet KPI fetcher as a Tool for agents.

Contains no business logic: it calls the same `fetch_kpis()` function that the
`GET /kpis` route uses, then adapts the result into a ToolResult. No LLM, no
parameters — fixed fleet-wide aggregates.
"""

from typing import Any

from app.core.interfaces import Tool, ToolResult
from app.kpis.fetcher import fetch_kpis


class KpiTool(Tool):
    name = "kpis"
    description = (
        "Return fleet-wide performance KPIs: success rate this/last week, "
        "average delivery attempts, incident rate, and COD collection rate. "
        "Deterministic and fast (no LLM). Use for a high-level health snapshot."
    )
    input_schema: dict[str, str] = {}

    def run(self, **kwargs: Any) -> ToolResult:
        try:
            metrics = fetch_kpis()
        except Exception as e:  # noqa: BLE001 — surface infra failure as ToolResult
            return ToolResult(ok=False, error=str(e))

        return ToolResult(ok=True, data=metrics)
