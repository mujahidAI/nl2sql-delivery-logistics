"""
Tool registry — discovery point for all tools available to agents.

The supervisor/planner consults the registry to learn which capabilities exist
(name + description) and to fetch a tool by name. Registering a new tool here is
the only change required to make it available to every agent.
"""

from app.core.interfaces import Tool
from app.tools.query_tool import QueryTool
from app.tools.dispute_tool import DisputeTool
from app.tools.kpi_tool import KpiTool
from app.tools.chart_tool import ChartTool
from app.tools.policy_tool import PolicyTool


class ToolRegistry:
    """Holds the set of tools agents may call, keyed by name."""

    def __init__(self, tools: list[Tool] | None = None) -> None:
        self._tools: dict[str, Tool] = {}
        for tool in tools or []:
            self.register(tool)

    def register(self, tool: Tool) -> None:
        if tool.name in self._tools:
            raise ValueError(f"Tool already registered: {tool.name!r}")
        self._tools[tool.name] = tool

    def get(self, name: str) -> Tool:
        try:
            return self._tools[name]
        except KeyError as exc:
            raise KeyError(f"Unknown tool: {name!r}") from exc

    def all(self) -> list[Tool]:
        return list(self._tools.values())

    def describe(self) -> list[dict]:
        """Return name+description+input_schema for each tool — for planner prompts."""
        return [
            {
                "name": t.name,
                "description": t.description,
                "input_schema": t.input_schema,
            }
            for t in self._tools.values()
        ]


def default_registry() -> ToolRegistry:
    """Build the registry with all built-in tools registered."""
    return ToolRegistry(
        [QueryTool(), DisputeTool(), KpiTool(), ChartTool(), PolicyTool()]
    )
