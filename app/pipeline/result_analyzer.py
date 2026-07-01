"""
Result Analyzer — interprets SQL query results in plain English.

Takes the user's original question, the executed SQL, and the scrubbed rows,
then asks gpt-4o to explain what the data means in business context.

Usage:
    from app.pipeline.result_analyzer import analyze_results
    analysis = analyze_results(question, sql, rows)
"""

import json
from langsmith import traceable

from app.core import llm
from app.core.prompts import RESULT_ANALYZER_SYSTEM

_MAX_ROWS_IN_PROMPT = 100  # cap rows sent to LLM to avoid token bloat


@traceable(name="result_analyzer", run_type="llm")
def analyze_results(question: str, sql: str, rows: list[dict]) -> str:
    """
    Generate a natural language analysis of SQL query results.

    Args:
        question: The original user question.
        sql:      The validated SQL that was executed.
        rows:     Scrubbed result rows from the DB.

    Returns:
        A plain-English analysis string.
    """
    client = llm.get_client()

    # Cap rows sent to the LLM — send a note if truncated
    truncated = len(rows) > _MAX_ROWS_IN_PROMPT
    display_rows = rows[:_MAX_ROWS_IN_PROMPT]
    rows_json = json.dumps(display_rows, indent=2, default=str)

    truncation_note = (
        f"\n\n(Note: only the first {_MAX_ROWS_IN_PROMPT} of {len(rows)} rows are shown above.)"
        if truncated
        else ""
    )

    user_message = (
        f"User question: {question}\n\n"
        f"Query results ({len(rows)} row{'s' if len(rows) != 1 else ''}):\n"
        f"{rows_json}"
        f"{truncation_note}"
    )

    response = client.chat.completions.create(
        model=llm.model_for("analysis"),
        messages=[
            {"role": "system", "content": RESULT_ANALYZER_SYSTEM},
            {"role": "user", "content": user_message},
        ],
        temperature=0.3,
    )

    return response.choices[0].message.content.strip()
