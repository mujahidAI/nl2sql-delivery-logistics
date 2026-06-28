"""
LLM access — the single place an OpenAI client is created and model names live.

Replaces the per-module `_get_client()` singletons that were scattered across
the pipeline and dispute packages. Modules call `get_client()` for the shared
client and `model_for(role)` to resolve a logical role to a concrete model name,
so model choices are configured in one place.
"""

from openai import OpenAI

from app.core import config  # noqa: F401 — ensures env is loaded before client use

# ── Model registry ─────────────────────────────────────────────────────────────
# Logical role → concrete model name. Change models here, not in domain modules.
GENERATION = "gpt-4o"
ANALYSIS = "gpt-4o"
SUMMARY = "gpt-4o"
GUARD = "gpt-4o-mini"
EXTRACTION = "gpt-4o-mini"
EMBEDDING = "text-embedding-3-small"

_MODELS: dict[str, str] = {
    "generation": GENERATION,
    "analysis": ANALYSIS,
    "summary": SUMMARY,
    "guard": GUARD,
    "extraction": EXTRACTION,
    "embedding": EMBEDDING,
}

_client: OpenAI | None = None


def get_client() -> OpenAI:
    """Return the shared, lazily-instantiated OpenAI client."""
    global _client
    if _client is None:
        _client = OpenAI()
    return _client


def model_for(role: str) -> str:
    """Resolve a logical role (e.g. 'generation') to a concrete model name."""
    try:
        return _MODELS[role]
    except KeyError as exc:
        raise ValueError(f"Unknown model role: {role!r}") from exc
