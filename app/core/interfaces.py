"""
Core interfaces — abstract contracts the rest of the system depends on.

Agents and the orchestrator depend on these abstractions, never on concrete
tool implementations. This enforces dependency inversion: implementations in
`app/tools/` implement `Tool`; consumers import only `Tool` / `ToolResult`.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


@dataclass
class ToolResult:
    """Uniform result envelope returned by every tool.

    Attributes:
        ok:    True if the tool completed its job, False on a handled failure.
        data:  Tool-specific payload (rows, summary, metrics, etc.).
        error: Human-readable failure reason when ok is False.
        meta:  Optional diagnostic metadata (sql, status, row_count, ...).
    """

    ok: bool
    data: Any = None
    error: str | None = None
    meta: dict[str, Any] = field(default_factory=dict)


class Tool(ABC):
    """A discrete capability an agent can invoke.

    A tool wraps existing business logic (a graph or a function) behind a
    uniform interface. Tools contain NO business logic of their own — they
    adapt inputs/outputs and delegate to the single source of truth.
    """

    #: Stable identifier used by the registry and by agents to select the tool.
    name: str
    #: One-line description the supervisor/planner uses to decide when to call it.
    description: str
    #: Maps each accepted argument name to a short description of what it expects.
    #: The planner uses this to construct valid tool calls. Empty means no args.
    input_schema: dict[str, str] = {}

    @abstractmethod
    def run(self, **kwargs: Any) -> ToolResult:
        """Execute the tool and return a ToolResult."""
        raise NotImplementedError
