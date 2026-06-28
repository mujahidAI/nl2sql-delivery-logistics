"""
Investigation agent — the "act" half of the ReAct loop.

Executes the tool the supervisor selected, via the ToolRegistry, and returns a
structured evidence item. Contains no planning logic and no business logic — it
only dispatches to a registered tool and adapts the ToolResult.
"""

from app.tools.registry import ToolRegistry


def run_tool(
    registry: ToolRegistry,
    step: int,
    tool_name: str,
    action_input: dict,
    thought: str,
) -> dict:
    """Execute one tool call and return an evidence item.

    Args:
        registry:     The tool registry to resolve the tool from.
        step:         1-based iteration index for this evidence item.
        tool_name:    Name of the tool the supervisor chose.
        action_input: Arguments for the tool, from the supervisor.
        thought:      Supervisor reasoning that led to this call.

    Returns:
        An evidence item dict (matches EvidenceItem in orchestrator/state.py).
    """
    base = {
        "step": step,
        "tool": tool_name,
        "action_input": action_input,
        "thought": thought,
    }

    try:
        tool = registry.get(tool_name)
    except KeyError as exc:
        return {**base, "ok": False, "data": None, "error": str(exc)}

    result = tool.run(**action_input)

    return {
        **base,
        "ok": result.ok,
        "data": result.data,
        "error": result.error,
    }
