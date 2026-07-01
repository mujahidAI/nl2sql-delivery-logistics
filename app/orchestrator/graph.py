"""
Orchestrator graph — the multi-agent investigation ReAct loop with reflection.

Wiring only; no business logic lives here. The graph alternates between the
supervisor (decide next step) and the investigation agent (run the chosen tool).
When the supervisor signals DONE, the critic reflects on whether the evidence
actually answers the goal: if COMPLETE the reporter writes the briefing; if
CONTINUE the loop returns to the supervisor with the critic's gap. Bounded by
max_iterations (tool steps) and max_critic_loops (re-plans).

    supervisor → (DONE / cap?) → critic → (COMPLETE / cap?) → report → END
         ↑__________ investigation _________|        |
         |________________ CONTINUE __________________|
"""

import json
import re

from langgraph.graph import StateGraph, END
from langgraph.types import interrupt, Command
from langgraph.checkpoint.memory import MemorySaver

from app.core import config as _config  # noqa: F401 
from app.core import llm
from app.core.prompts import APPROVAL_RECOMMENDATION_SYSTEM
from app.orchestrator.state import AgentState
from app.agents.supervisor import decide_next_step
from app.agents.investigation import run_tool
from app.agents.critic import assess
from app.agents.reporter import synthesize_report
from app.tools.registry import default_registry
from app.memory import store as evidence_store
from app.audit.logger import log_investigation


def _build_recommendation(goal: str, evidence: list[dict]) -> dict:
    """Call the LLM to produce an APPROVE/REJECT recommendation for the human reviewer."""
    evidence_text = json.dumps(
        [
            {
                "tool": item.get("tool"),
                "ok": item.get("ok"),
                "data": item.get("data"),
                "error": item.get("error"),
            }
            for item in evidence
        ],
        indent=2,
    )
    user_message = (
        f"Investigation goal: {goal}\n\n"
        f"Evidence gathered:\n{evidence_text}"
    )
    try:
        client = llm.get_client()
        response = client.chat.completions.create(
            model=llm.model_for("generation"),
            messages=[
                {"role": "system", "content": APPROVAL_RECOMMENDATION_SYSTEM},
                {"role": "user", "content": user_message},
            ],
            temperature=0,
        )
        raw = response.choices[0].message.content or "{}"
        # Strip markdown code fences the LLM sometimes wraps around JSON
        raw = re.sub(r"^```(?:json)?\s*", "", raw.strip(), flags=re.IGNORECASE)
        raw = re.sub(r"\s*```$", "", raw.strip())
        return json.loads(raw)
    except Exception:  # noqa: BLE001
        return {
            "recommendation": "REVIEW",
            "confidence": "LOW",
            "reason": "Could not generate an automated recommendation. Please review the evidence manually.",
            "key_risks": "",
        }

DEFAULT_MAX_ITERATIONS = 6
DEFAULT_MAX_CRITIC_LOOPS = 2

_SENSITIVE_GOAL_RE = re.compile(
    r"refund|escalat|compensat|cancel|reimburs", re.IGNORECASE
)


_registry = default_registry()

# In-memory checkpointer — persists paused state across the interrupt/resume gap,
_checkpointer = MemorySaver()


def supervisor_node(state: AgentState) -> AgentState:
    try:
        decision = decide_next_step(
            goal=state["goal"],
            tools=_registry.describe(),
            evidence=state.get("evidence", []),
            critic_feedback=state.get("critic_feedback", ""),
        )
        return {
            "thought": decision["thought"],
            "next_action": decision["action"],
            "next_action_input": decision["action_input"],
        }
    except Exception as e:  # noqa: BLE001 
        return {"status": "planning_failed", "error_reason": str(e)}


def investigation_node(state: AgentState) -> AgentState:
    step = state.get("iterations", 0) + 1
    item = run_tool(
        registry=_registry,
        step=step,
        tool_name=state["next_action"],
        action_input=state.get("next_action_input", {}),
        thought=state.get("thought", ""),
    )

    # Persist to the durable evidence store, keyed by investigation id.
    investigation_id = state.get("investigation_id")
    if investigation_id:
        evidence_store.add(investigation_id, item)

    return {
        "iterations": step,
        "evidence": state.get("evidence", []) + [item],
    }


def critic_node(state: AgentState) -> AgentState:
    """Reflect on whether the evidence answers the goal.

    Returns a verdict and, when continuing, the gap plus an incremented loop count.
    """
    verdict = assess(goal=state["goal"], evidence=state.get("evidence", []))

    if verdict["verdict"] == "CONTINUE":
        return {
            "critic_verdict": "CONTINUE",
            "critic_feedback": verdict.get("gap", ""),
            "critic_loops": state.get("critic_loops", 0) + 1,
        }

    return {"critic_verdict": "COMPLETE", "critic_feedback": ""}


def _audit_investigation(
    state: AgentState, status: str, hitl_status: str | None = None
) -> None:
    """Write an audit-log entry summarizing the investigation outcome."""
    evidence = state.get("evidence", [])
    log_investigation(
        goal=state.get("goal", ""),
        investigation_id=state.get("investigation_id", ""),
        status=status,
        iterations=state.get("iterations", 0),
        tools_used=[item.get("tool") for item in evidence],
        hitl_status=hitl_status if hitl_status is not None else state.get("hitl_status"),
        error_reason=state.get("error_reason"),
    )


def _needs_approval(state: AgentState) -> bool:
    """Deterministically decide whether the pending action needs human sign-off.

    Sensitive if the goal mentions a consequential theme (refund/escalation/etc.)
    or the investigation touched the dispute tool (customer-facing case).
    """
    if _SENSITIVE_GOAL_RE.search(state.get("goal", "")):
        return True
    return any(item.get("tool") == "dispute" for item in state.get("evidence", []))


def approval_gate_node(state: AgentState) -> AgentState:
    """Build the pending action and flag whether human approval is required."""
    evidence = state.get("evidence", [])
    requires = _needs_approval(state)

    # Extract the dispute case_summary (if any) so the reviewer sees the
    # actual finding rather than having to expand the evidence trail.
    case_summary: str | None = None
    for item in evidence:
        if item.get("tool") == "dispute" and item.get("ok"):
            data = item.get("data") or {}
            if isinstance(data, dict) and data.get("case_summary"):
                case_summary = data["case_summary"]
                break

    recommendation = _build_recommendation(state.get("goal", ""), evidence)

    pending_action = {
        "type": "report",
        "summary": (
            "Review the gathered evidence and approve generating the final "
            "executive report and any recommended action."
        ),
        "case_summary": case_summary,
        "recommendation": recommendation.get("recommendation", "REVIEW"),
        "recommendation_confidence": recommendation.get("confidence", "LOW"),
        "recommendation_reason": recommendation.get("reason", ""),
        "recommendation_risk": recommendation.get("key_risks", ""),
        "evidence_count": len(evidence),
        "tools_used": [item.get("tool") for item in evidence],
    }

    return {
        "requires_approval": requires,
        "pending_action": pending_action,
        "hitl_status": "awaiting_approval" if requires else "approved",
    }


def approval_node(state: AgentState) -> AgentState:
    """Pause for human review; resumes with the human's decision.

    The interrupt suspends the graph and surfaces the pending action to the caller.
    On resume, the provided value is interpreted as the decision payload.
    """
    payload = interrupt({"pending_action": state.get("pending_action", {})})

    # payload may be a bare string ("approve") or a dict {decision, note}.
    if isinstance(payload, dict):
        decision = (payload.get("decision") or "approve").lower()
        note = payload.get("note", "")
    else:
        decision = str(payload or "approve").lower()
        note = ""

    if decision == "reject":
        _audit_investigation(state, status="rejected", hitl_status="rejected")
        return {
            "human_decision": "reject",
            "human_note": note,
            "hitl_status": "rejected",
            "status": "rejected",
        }

    return {
        "human_decision": decision,  # approve | edit
        "human_note": note,
        "hitl_status": "approved",
    }


def report_node(state: AgentState) -> AgentState:
    report = synthesize_report(
        goal=state["goal"],
        evidence=state.get("evidence", []),
    )
    _audit_investigation(state, status="success")
    return {"final_report": report, "status": "success"}


# ── Routing ───────────────────────────────────────────────────────────────────


def _route_after_supervisor(state: AgentState) -> str:
    """Decide where to go after the supervisor step.

    - Planner failure ends the run immediately (preserving the error status).
    - DONE or hitting the iteration cap routes to the critic for reflection.
    - Otherwise, act on the chosen tool.
    """
    if state.get("status") == "planning_failed":
        return "end"

    max_iters = state.get("max_iterations", DEFAULT_MAX_ITERATIONS)
    if state.get("iterations", 0) >= max_iters:
        return "critic"

    if (state.get("next_action") or "DONE").upper() == "DONE":
        return "critic"

    return "investigation"


def _route_after_critic(state: AgentState) -> str:
    """Decide whether to re-plan (CONTINUE) or move toward the report.

    Re-planning is allowed only if the critic asked to continue AND neither the
    critic-loop cap nor the tool-step cap has been reached. Otherwise proceed to
    the approval gate (which decides whether a human must sign off).
    """
    max_iters = state.get("max_iterations", DEFAULT_MAX_ITERATIONS)
    max_critic = state.get("max_critic_loops", DEFAULT_MAX_CRITIC_LOOPS)

    can_continue = (
        state.get("critic_verdict") == "CONTINUE"
        and state.get("critic_loops", 0) <= max_critic
        and state.get("iterations", 0) < max_iters
    )

    return "supervisor" if can_continue else "approval_gate"


def _route_after_gate(state: AgentState) -> str:
    """Pause for human approval when required, otherwise go straight to report."""
    return "approval" if state.get("requires_approval") else "report"


def _route_after_approval(state: AgentState) -> str:
    """A rejection ends the run; approval/edit proceeds to the report."""
    return "end" if state.get("hitl_status") == "rejected" else "report"


# ── Build graph ───────────────────────────────────────────────────────────────


def build_orchestrator_graph() -> StateGraph:
    g = StateGraph(AgentState)

    g.add_node("supervisor", supervisor_node)
    g.add_node("investigation", investigation_node)
    g.add_node("critic", critic_node)
    g.add_node("approval_gate", approval_gate_node)
    g.add_node("approval", approval_node)
    g.add_node("report", report_node)

    g.set_entry_point("supervisor")

    g.add_conditional_edges(
        "supervisor",
        _route_after_supervisor,
        {"investigation": "investigation", "critic": "critic", "end": END},
    )
    # After acting, always return to the supervisor to decide the next step.
    g.add_edge("investigation", "supervisor")
    g.add_conditional_edges(
        "critic",
        _route_after_critic,
        {"supervisor": "supervisor", "approval_gate": "approval_gate"},
    )
    g.add_conditional_edges(
        "approval_gate",
        _route_after_gate,
        {"approval": "approval", "report": "report"},
    )
    g.add_conditional_edges(
        "approval",
        _route_after_approval,
        {"report": "report", "end": END},
    )
    g.add_edge("report", END)

    return g


orchestrator_graph = build_orchestrator_graph().compile(checkpointer=_checkpointer)


# ── Runners ───────────────────────────────────────────────────────────────────
# Encapsulate thread config + interrupt detection so the API layer stays thin and
# free of orchestration concerns.


def _shape_result(investigation_id: str, state: dict) -> dict:
    """Build a uniform result dict from a (possibly paused) graph state."""
    evidence = state.get("evidence", [])
    charts = [
        item["data"]
        for item in evidence
        if item.get("tool") == "chart" and item.get("ok") and item.get("data")
    ]
    return {
        "goal": state.get("goal", ""),
        "status": state.get("status", "success"),
        "investigation_id": investigation_id,
        "final_report": state.get("final_report"),
        "evidence": evidence,
        "charts": charts,
        "iterations": state.get("iterations", 0),
        "requires_approval": state.get("requires_approval", False),
        "hitl_status": state.get("hitl_status"),
        "pending_action": state.get("pending_action"),
        "error_reason": state.get("error_reason"),
    }


def start_investigation(
    investigation_id: str,
    goal: str,
    max_iterations: int,
    max_critic_loops: int,
) -> dict:
    """Run an investigation; may pause at the approval interrupt.

    Returns a shaped result dict. If paused, status is 'awaiting_approval' and
    pending_action is populated; otherwise the final report is present.
    """
    config = {"configurable": {"thread_id": investigation_id}}

    orchestrator_graph.invoke(
        {
            "goal": goal,
            "max_iterations": max_iterations,
            "max_critic_loops": max_critic_loops,
            "investigation_id": investigation_id,
            "iterations": 0,
            "critic_loops": 0,
            "evidence": [],
        },
        config=config,
    )

    snapshot = orchestrator_graph.get_state(config)
    result = _shape_result(investigation_id, snapshot.values)
    if snapshot.next:
        result["status"] = "awaiting_approval"
    return result


def resume_investigation(investigation_id: str, decision: str, note: str = "") -> dict:
    """Resume a paused investigation with the human's decision.

    Raises KeyError if there is no paused investigation for the given id.
    """
    config = {"configurable": {"thread_id": investigation_id}}

    snapshot = orchestrator_graph.get_state(config)
    if not snapshot.next:
        raise KeyError(investigation_id)

    orchestrator_graph.invoke(
        Command(resume={"decision": decision, "note": note}),
        config=config,
    )

    final = orchestrator_graph.get_state(config)
    return _shape_result(investigation_id, final.values)
