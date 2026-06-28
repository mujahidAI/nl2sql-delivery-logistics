"""
Identifier Extractor — resolves user input to an order_id.

Fast path: bare integer or "#NNN" → used directly.
LLM path: free text → gpt-4o-mini extracts the order_id if present.
If no order_id can be found, returns None so the graph can prompt the user.

Usage:
    from app.dispute.identifier_extractor import extract_identifier
    order_id, method = extract_identifier("my order 42 never arrived")
"""

import re
import json
from langsmith import traceable

from app.core import llm
from app.core.prompts import IDENTIFIER_EXTRACTOR_SYSTEM

# Regex: bare integer or #NNN (the whole input is just a number)
_DIRECT_ID_RE = re.compile(r"^\s*#?(\d+)\s*$")


@traceable(name="identifier_extractor", run_type="llm")
def extract_identifier(raw_input: str) -> tuple[int | None, str]:
    """
    Resolve raw user input to an order_id.

    Args:
        raw_input: Raw string from the CS rep.

    Returns:
        Tuple of (order_id | None, extraction_method)
        - extraction_method: "direct" | "llm_extracted" | "not_found"
    """
    # Fast path — bare integer or #NNN
    match = _DIRECT_ID_RE.match(raw_input.strip())
    if match:
        return int(match.group(1)), "direct"

    # LLM extraction path
    client = llm.get_client()
    response = client.chat.completions.create(
        model=llm.model_for("extraction"),
        messages=[
            {"role": "system", "content": IDENTIFIER_EXTRACTOR_SYSTEM},
            {"role": "user", "content": raw_input},
        ],
        temperature=0,
        response_format={"type": "json_object"},
    )

    data = json.loads(response.choices[0].message.content or "{}")
    order_id = data.get("order_id")

    if order_id is not None:
        return int(order_id), "llm_extracted"

    return None, "not_found"
