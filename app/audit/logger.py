"""
Audit Logger — append-only JSONL audit trail for every query attempt.

Called by the LangGraph graph node after each pipeline run (success or failure).
Writes one JSON line per entry to app/audit/audit.log.

Usage:
    from app.audit.logger import log_query
    log_query(
        user_input="show total orders last month",
        generated_sql="SELECT COUNT(*) FROM orders ...",
        status="success",
        row_count=1,
    )
"""

import json
import logging
import os
from datetime import datetime, timezone
from typing import Literal

_LOG_PATH = os.path.join(os.path.dirname(__file__), "audit.log")

# Dedicated logger — writes raw JSON lines, no default formatting
_logger = logging.getLogger("audit")
_logger.setLevel(logging.INFO)
_logger.propagate = False  # don't bubble up to root logger

if not _logger.handlers:
    _handler = logging.FileHandler(_LOG_PATH, encoding="utf-8")
    _handler.setFormatter(logging.Formatter("%(message)s"))
    _logger.addHandler(_handler)

Status = Literal["success", "guard_blocked", "validation_failed", "execution_failed"]


def log_query(
    user_input: str,
    status: Status,
    generated_sql: str | None = None,
    error_reason: str | None = None,
    row_count: int = 0,
) -> None:
    """
    Write a structured audit entry for a pipeline run.

    Args:
        user_input:    The raw user question that entered the pipeline.
        status:        Outcome of the pipeline run.
        generated_sql: SQL produced by the generator (None if blocked before generation).
        error_reason:  Human-readable failure reason (None on success).
        row_count:     Number of rows returned to the user (0 on failure).
    """
    entry = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "user_input": user_input,
        "generated_sql": generated_sql,
        "status": status,
        "error_reason": error_reason,
        "row_count": row_count,
    }
    _logger.info(json.dumps(entry))


def log_investigation(
    goal: str,
    investigation_id: str,
    status: str,
    iterations: int = 0,
    tools_used: list[str] | None = None,
    hitl_status: str | None = None,
    error_reason: str | None = None,
) -> None:
    """
    Write a structured audit entry for a multi-agent investigation run.

    Shares the same JSONL audit log as log_query, tagged with kind="investigation"
    so the two streams can be distinguished when reading the log.

    Args:
        goal:             The user's investigation goal.
        investigation_id: The run's id (also the EvidenceStore / checkpointer key).
        status:           Outcome (success | rejected | planning_failed | ...).
        iterations:       Number of tool steps taken.
        tools_used:       Names of the tools invoked, in order.
        hitl_status:      Human-in-the-loop outcome, if any.
        error_reason:     Human-readable failure reason (None on success).
    """
    entry = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "kind": "investigation",
        "investigation_id": investigation_id,
        "goal": goal,
        "status": status,
        "iterations": iterations,
        "tools_used": tools_used or [],
        "hitl_status": hitl_status,
        "error_reason": error_reason,
    }
    _logger.info(json.dumps(entry))
