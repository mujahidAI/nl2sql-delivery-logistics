"""
Critic agent — reflection on evidence sufficiency.

Runs once the supervisor signals it is done gathering evidence. Decides whether
the evidence actually answers the goal (COMPLETE) or whether one material piece is
still missing (CONTINUE, with a concrete gap to address). This is the reflection
half of the loop; it influences control flow but does not gather evidence itself.
"""

import json

from langsmith import traceable

from app.core import llm
from app.core.prompts import CRITIC_SYSTEM


@traceable(name="critic_assess", run_type="llm")
def assess(goal: str, evidence: list[dict]) -> dict:
    """Judge whether the evidence sufficiently answers the goal.

    Args:
        goal:     The user's investigation goal.
        evidence: The evidence gathered so far.

    Returns:
        dict with keys: verdict ("COMPLETE" | "CONTINUE"), reason (str), gap (str).
    """
    client = llm.get_client()

    user_message = (
        f"Investigation goal:\n{goal}\n\n"
        f"Evidence:\n{json.dumps(evidence, indent=2, default=str)}"
    )

    response = client.chat.completions.create(
        model=llm.model_for("generation"),
        messages=[
            {"role": "system", "content": CRITIC_SYSTEM},
            {"role": "user", "content": user_message},
        ],
        temperature=0,
        response_format={"type": "json_object"},
    )

    data = json.loads(response.choices[0].message.content or "{}")

    verdict = (data.get("verdict") or "COMPLETE").upper()
    if verdict not in ("COMPLETE", "CONTINUE"):
        verdict = "COMPLETE"

    return {
        "verdict": verdict,
        "reason": data.get("reason", ""),
        "gap": data.get("gap", ""),
    }
