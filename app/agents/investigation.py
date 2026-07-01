"""
Investigation agent — the execution ("act") half of the ReAct loop.

Responsibilities:
- Resolve a named tool from the ToolRegistry.
- Invoke it with the arguments provided by the supervisor.
- Normalize the raw ToolResult into a structured evidence item.

This module is intentionally narrow in scope: it contains no planning logic,
no retry logic, and no domain knowledge. All decision-making lives in the
supervisor; this agent purely executes and reports back.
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
