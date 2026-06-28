"""
Evidence store — durable home for investigation evidence.

An investigation accumulates evidence (one item per tool call). The orchestrator
state carries the working set for the ReAct loop, but the EvidenceStore is the
record of truth, keyed by investigation_id. This separates ephemeral loop state
from the persisted evidence trail.

In-memory for now (mirrors app/session.py). A persistent backend is a later concern.
"""

import uuid

_store: dict[str, list[dict]] = {}


def new_investigation() -> str:
    """Allocate a new investigation id and initialize its evidence list."""
    investigation_id = str(uuid.uuid4())
    _store[investigation_id] = []
    return investigation_id


def add(investigation_id: str, item: dict) -> None:
    """Append one evidence item to an investigation's trail."""
    _store.setdefault(investigation_id, []).append(item)


def get(investigation_id: str) -> list[dict] | None:
    """Return the evidence trail for an investigation, or None if unknown."""
    return _store.get(investigation_id)
