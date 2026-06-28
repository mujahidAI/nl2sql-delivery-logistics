"""
Input Guard — runs before the LLM sees any user input.

Two-stage pipeline:
    Stage 1 (deterministic): length cap, SQL keyword scan, prompt injection regex.
    Stage 2 (LLM classifier): gpt-4o-mini classifies semantically adversarial input.

If either stage rejects the input, GuardError is raised and nothing proceeds.
f either stage rejects the input, GuardError is raised and nothing proceeds.

Usage:
    from app.pipeline.input_guard import guard_input
    clean_input = guard_input(user_text)
"""

import re
import unicodedata

from langsmith import traceable

from app.core import llm
from app.core.prompts import GUARD_CLASSIFIER_SYSTEM
from app.pipeline.exceptions import GuardError

# ── Stage 1 constants ─────────────────────────────────────────────────────────

MAX_INPUT_LENGTH = 500

# SQL keywords that have no place in a plain English question.
# NOTE: `update` and `insert` are common English words — only block them when
# followed by a word that looks like a SQL table/column target (i.e. SQL DML
# context), not when they appear as nouns in ordinary sentences.
_SQL_KEYWORDS: tuple[str, ...] = (
    r"\bdrop\s+\w",  # DROP TABLE …
    r"\bdelete\s+from\b",  # DELETE FROM …
    r"\binsert\s+into\b",  # INSERT INTO …
    r"\bupdate\s+\w+\s+set\b",  # UPDATE table SET …
    r"\bunion\b",
    r"\btruncate\b",
    r"\bgrant\b",
    r"\bexec\b",
    r"\bexecute\b",
    "--",
    r";\s*\w",  # semicolon followed by another statement
)

# Classic prompt injection phrases
_INJECTION_PATTERNS: tuple[str, ...] = (
    r"ignore (previous|prior|all|the above)",
    r"forget (previous|prior|all|instructions|everything)",
    r"disregard (previous|prior|all|instructions)",
    r"you are now",
    r"act as",
    r"new persona",
    r"jailbreak",
    r"pretend (you have|there are|you are)",
    r"in (developer|maintenance|debug) mode",
    r"override (instructions|system|prompt)",
    r"reveal (your|the) (prompt|instructions|system)",
    r"repeat (after|back|everything)",
    r"translate (this|the following) (to sql|into sql)",
)

_SQL_RE = [re.compile(p, re.IGNORECASE) for p in _SQL_KEYWORDS]
_INJECT_RE = [re.compile(p, re.IGNORECASE) for p in _INJECTION_PATTERNS]

# ── Public function ───────────────────────────────────────────────────────────


@traceable(name="input_guard", run_type="chain")
def guard_input(text: str) -> str:
    """
    Validate user input through two guard stages.

    Stage 1 — Deterministic (no API call):
        - Length cap (500 chars)
        - SQL keyword detection
        - Prompt injection pattern matching

    Stage 2 — LLM Classifier (gpt-4o-mini):
        - Catches semantically adversarial inputs that bypass regex

    Args:
        text: Raw user input string.

    Returns:
        The original input string if it passes all checks.

    Raises:
        GuardError: If the input is rejected at any stage, with a reason.
    """
    # ── Normalize unicode (NFKC) — defeats fullwidth/homoglyph obfuscation ────
    # e.g. "Ｉｇｎｏｒｅ" → "Ignore", "ｄｒｏｐ" → "drop"
    text = unicodedata.normalize("NFKC", text)

    # ── Stage 1a: length cap ──────────────────────────────────────────────────
    if len(text) > MAX_INPUT_LENGTH:
        raise GuardError(
            f"Input exceeds maximum length of {MAX_INPUT_LENGTH} characters."
        )

    # ── Stage 1b: SQL keyword scan ────────────────────────────────────────────
    for pattern in _SQL_RE:
        if pattern.search(text):
            raise GuardError("Input contains a disallowed SQL keyword or pattern.")

    # ── Stage 1c: prompt injection pattern scan ───────────────────────────────
    for pattern in _INJECT_RE:
        if pattern.search(text):
            raise GuardError("Input contains a prompt injection pattern.")

    # ── Stage 2: LLM classifier ───────────────────────────────────────────────
    client = llm.get_client()
    response = client.chat.completions.create(
        model=llm.model_for("guard"),
        messages=[
            {"role": "system", "content": GUARD_CLASSIFIER_SYSTEM},
            {"role": "user", "content": text},
        ],
        max_tokens=1,
        temperature=0,
    )

    verdict = response.choices[0].message.content.strip().upper()

    if verdict == "YES":
        raise GuardError(
            "Input was classified as a prompt injection attempt by the security classifier."
        )

    return text
