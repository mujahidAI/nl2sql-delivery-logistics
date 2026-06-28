"""
Chart tool — turns tabular rows into a Vega-Lite chart spec.

Pure transformation: no DB, no LLM. Produces a Vega-Lite spec dict that a
frontend (e.g. Streamlit's st.vega_lite_chart) can render directly. Keeps the
backend data-only and free of plotting dependencies.
"""

from typing import Any

from app.core.interfaces import Tool, ToolResult

_SUPPORTED_TYPES = {"bar", "line", "point", "area", "arc"}

# Vega-Lite mark for each logical chart type. "pie" maps to an arc mark.
_MARK_FOR = {
    "bar": "bar",
    "line": "line",
    "point": "point",
    "area": "area",
    "pie": "arc",
}


class ChartTool(Tool):
    name = "chart"
    description = (
        "Build a chart specification from tabular rows (e.g. the rows returned by "
        "the query tool). Produces a Vega-Lite spec the UI can render. Use to "
        "visualize a result set as a bar, line, area, point, or pie chart."
    )
    input_schema = {
        "data": "List of row dicts to plot (typically rows from a prior query result).",
        "chart_type": "One of: bar, line, area, point, pie.",
        "x": "Field name for the x-axis (or category for pie).",
        "y": "Field name for the y-axis (or value/angle for pie).",
        "title": "Optional chart title.",
    }

    def run(self, **kwargs: Any) -> ToolResult:
        data = kwargs.get("data")
        chart_type = (kwargs.get("chart_type") or "bar").lower()
        x = kwargs.get("x")
        y = kwargs.get("y")
        title = kwargs.get("title")

        if not isinstance(data, list) or not data:
            return ToolResult(ok=False, error="`data` must be a non-empty list of rows.")
        if not x or not y:
            return ToolResult(ok=False, error="`x` and `y` field names are required.")
        if chart_type not in _MARK_FOR:
            return ToolResult(
                ok=False,
                error=f"Unsupported chart_type {chart_type!r}. "
                f"Use one of: bar, line, area, point, pie.",
            )

        spec = self._build_spec(data, chart_type, x, y, title)
        return ToolResult(ok=True, data=spec, meta={"chart_type": chart_type})

    @staticmethod
    def _build_spec(
        data: list[dict], chart_type: str, x: str, y: str, title: str | None
    ) -> dict:
        if chart_type == "pie":
            encoding = {
                "theta": {"field": y, "type": "quantitative"},
                "color": {"field": x, "type": "nominal"},
            }
        else:
            encoding = {
                "x": {"field": x, "type": "nominal"},
                "y": {"field": y, "type": "quantitative"},
            }

        spec: dict = {
            "$schema": "https://vega.github.io/schema/vega-lite/v5.json",
            "mark": _MARK_FOR[chart_type],
            "encoding": encoding,
            "data": {"values": data},
        }
        if title:
            spec["title"] = title

        return spec
