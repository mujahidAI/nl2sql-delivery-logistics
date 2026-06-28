"""
Supervisor agent — the planner/brain of the investigation.

Never touches the database. Given the goal, the available tools, and the evidence
gathered so far, it decides the single next action (which tool to call, with which
arguments) or signals DONE. This is the "reason" half of the ReAct loop.
"""

import json

from langsmith import traceable

from app.core import llm
from app.core.prompts import PLANNER_SYSTEM


@traceable(name="supervisor_decide", run_type="llm")
def decide_next_step(
    goal: str,
    tools: list[dict],
    evidence: list[dict],
    critic_feedback: str = "",
) -> dict:
    """Decide the next investigation step.

    Args:
        goal:            The user's investigation goal.
        tools:           Tool descriptors from ToolRegistry.describe() (name,
                         description, input_schema).
        evidence:        Evidence gathered so far (list of EvidenceItem-like dicts).
        critic_feedback: Optional gap raised by the critic on a prior pass; when
                         present, the planner should address it next.

    Returns:
        dict with keys: thought (str), action (str — tool name or "DONE"),
        action_input (dict).
    """
    client = llm.get_client()

    feedback_block = (
        f"\n\nThe critic flagged this gap to address next:\n{critic_feedback}"
        if critic_feedback
        else ""
    )

    user_message = (
        f"Investigation goal:\n{goal}\n\n"
        f"Available tools:\n{json.dumps(tools, indent=2)}\n\n"
        f"Evidence gathered so far:\n{json.dumps(evidence, indent=2, default=str)}"
        f"{feedback_block}"
    )

    response = client.chat.completions.create(
        model=llm.model_for("generation"),
        messages=[
            {"role": "system", "content": PLANNER_SYSTEM},
            {"role": "user", "content": user_message},
        ],
        temperature=0,
        response_format={"type": "json_object"},
    )

    data = json.loads(response.choices[0].message.content or "{}")

    return {
        "thought": data.get("thought", ""),
        "action": data.get("action", "DONE"),
        "action_input": data.get("action_input") or {},
    }
