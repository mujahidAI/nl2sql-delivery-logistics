"""
Dispute Summarizer — turns a CaseFile into a case summary + customer reply draft.

Uses gpt-4o to produce two outputs in a single call:
    - case_summary:    structured internal factual breakdown for CS rep
    - response_draft:  customer-facing reply draft ready to send or edit

Usage:
    from app.dispute.summarizer import summarize_dispute
    summary, draft = summarize_dispute(raw_input, case_file)
"""

import json
from decimal import Decimal
from datetime import datetime
from langsmith import traceable

from app.core import llm
from app.core.prompts import DISPUTE_SUMMARIZER_SYSTEM
from app.dispute.state import CaseFile


def _serialize(obj) -> str:
    """JSON-safe serialization for Decimal and datetime types from psycopg2."""
    if isinstance(obj, Decimal):
        return str(obj)
    if isinstance(obj, datetime):
        return obj.isoformat()
    raise TypeError(f"Object of type {type(obj)} is not JSON serializable")


@traceable(name="dispute_summarizer", run_type="llm")
def summarize_dispute(
    raw_input: str,
    case_file: CaseFile,
) -> tuple[str, str]:
    """
    Generate a case summary and response draft from a CaseFile.

    Args:
        raw_input:  Original CS rep input (for context).
        case_file:  Complete case data assembled by case_builder.

    Returns:
        Tuple of (case_summary, response_draft).
    """
    client = llm.get_client()

    case_json = json.dumps(dict(case_file), indent=2, default=_serialize)

    user_message = f"CS Rep input: {raw_input}\n\n" f"Case data:\n{case_json}"

    response = client.chat.completions.create(
        model=llm.model_for("summary"),
        messages=[
            {"role": "system", "content": DISPUTE_SUMMARIZER_SYSTEM},
            {"role": "user", "content": user_message},
        ],
        temperature=0.3,
        response_format={"type": "json_object"},
    )

    raw_json = response.choices[0].message.content or "{}"
    data = json.loads(raw_json)

    return data.get("case_summary", ""), data.get("response_draft", "")
