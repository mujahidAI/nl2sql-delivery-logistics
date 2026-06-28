"""
Shared orchestration state for the multi-agent investigation graph.

AgentState is the single object that flows through the supervisor <-> investigation
ReAct loop. It carries the goal, the accumulated evidence, the supervisor's latest
decision, loop bookkeeping, and the final report.

Evidence is kept inline here for M2 (investigations are short). When investigations
grow, the bulk payload moves to app/memory/ and this state holds references only.
"""

from typing import TypedDict


class EvidenceItem(TypedDict, total=False):
    """One step of gathered evidence (the outcome of a single tool call)."""

    step: int  # 1-based iteration index
    tool: str  # tool name that was invoked
    action_input: dict  # arguments passed to the tool
    thought: str  # supervisor's reasoning for this step
    ok: bool  # whether the tool succeeded
    data: object  # ToolResult.data payload
    error: str | None  # failure reason when ok is False


class AgentState(TypedDict, total=False):
    # ── Inputs ─────────────────────────────────────────────────────────────────
    goal: str  # the user's investigation goal
    max_iterations: int  # hard cap on supervisor steps (runaway-loop guard)
    max_critic_loops: int  # hard cap on critic-driven re-plans
    investigation_id: str  # key into the EvidenceStore for this run

    # ── Working memory ─────────────────────────────────────────────────────────
    iterations: int  # how many tool steps have run so far
    critic_loops: int  # how many times the critic sent the loop back
    critic_feedback: str  # the critic's latest gap, injected into planning
    critic_verdict: str  # COMPLETE | CONTINUE from the last critic pass
    evidence: list[EvidenceItem]  # accumulated tool results

    # ── Supervisor decision (per loop) ─────────────────────────────────────────
    next_action: str  # tool name to run next, or "DONE"
    next_action_input: dict  # arguments for the next tool
    thought: str  # supervisor reasoning for the current step

    # ── Human-in-the-loop ──────────────────────────────────────────────────────
    requires_approval: bool  # whether the pending action needs human sign-off
    pending_action: dict  # what the human is being asked to approve
    human_decision: str  # approve | reject | edit (set on resume)
    human_note: str  # optional note/edit supplied by the human
    hitl_status: str  # awaiting_approval | approved | rejected

    # ── Outputs ────────────────────────────────────────────────────────────────
    final_report: str  # synthesized executive report
    status: str  # success | planning_failed | rejected | error
    error_reason: str | None
