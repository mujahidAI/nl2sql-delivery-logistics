"""
Central configuration — the single place the environment is loaded.

Importing this module calls load_dotenv() exactly once. Every other module
that needs configuration imports from here instead of calling load_dotenv()
or os.getenv() directly. This keeps configuration in one place and guarantees
the environment is loaded before any setting is read.
"""

import os
from dataclasses import dataclass

from dotenv import load_dotenv

# Load the .env file exactly once, at import time.
load_dotenv()


@dataclass(frozen=True)
class Settings:
    """Immutable snapshot of the application's environment configuration."""

    openai_api_key: str | None
    nl_agent_db_url: str | None
    langsmith_tracing: str | None
    langsmith_endpoint: str | None
    langsmith_api_key: str | None
    langsmith_project: str | None


settings = Settings(
    openai_api_key=os.getenv("OPENAI_API_KEY"),
    nl_agent_db_url=os.getenv("NL_AGENT_DB_URL"),
    langsmith_tracing=os.getenv("LANGSMITH_TRACING"),
    langsmith_endpoint=os.getenv("LANGSMITH_ENDPOINT"),
    langsmith_api_key=os.getenv("LANGSMITH_API_KEY"),
    langsmith_project=os.getenv("LANGSMITH_PROJECT"),
)
