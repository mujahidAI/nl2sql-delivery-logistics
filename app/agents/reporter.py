"""
Reporter agent — synthesizes gathered evidence into an executive report.

Runs once at the end of the investigation. Given the goal and the full evidence
trail, it produces a concise, business-language briefing. It does not gather new
evidence and must not invent facts beyond what the evidence contains.
"""

import json

from langsmith import traceable

from app.core import llm
from app.core.prompts import INVESTIGATION_SYNTHESIS_SYSTEM


@traceable(name="reporter_synthesize", run_type="llm")
def synthesize_report(goal: str, evidence: list[dict]) -> str:
    """Produce an executive report answering the goal from the evidence.

    Args:
        goal:     The user's investigation goal.
        evidence: The full evidence trail from the investigation.

    Returns:
        A plain-text executive report.
    """
    client = llm.get_client()

    user_message = (
        f"Investigation goal:\n{goal}\n\n"
        f"Evidence:\n{json.dumps(evidence, indent=2, default=str)}"
    )

    response = client.chat.completions.create(
        model=llm.model_for("analysis"),
        messages=[
            {"role": "system", "content": INVESTIGATION_SYNTHESIS_SYSTEM},
            {"role": "user", "content": user_message},
        ],
        temperature=0.3,
    )

    return response.choices[0].message.content.strip()
