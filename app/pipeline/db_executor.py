"""
DB Executor — runs validated SQL as the read-only nl_agent user.

Connects using NL_AGENT_DB_URL from the environment (nl_agent has SELECT-only
privileges). Sets a 5-second statement timeout at session level so runaway
queries are killed server-side. Returns results as a list of dicts.

Usage:
    from app.pipeline.db_executor import execute_sql
    rows = execute_sql(validated_sql)
"""

import os
import psycopg2
import psycopg2.extras

from app.core import config  # noqa: F401 — loads .env on import
from app.pipeline.exceptions import ExecutionError

STATEMENT_TIMEOUT_MS = 5000  # 5 seconds — Postgres enforces this server-side
MAX_ROWS = 100  # belt-and-suspenders cap (validator already injects LIMIT)


def execute_sql(sql: str) -> list[dict]:
    """
    Execute a validated SELECT statement as the nl_agent read-only user.

    Args:
        sql: Validated SQL string from sql_validator.

    Returns:
        List of row dicts with column names as keys, capped at MAX_ROWS.

    Raises:
        ExecutionError: On any database error (syntax, permission, timeout, etc.)
        EnvironmentError: If NL_AGENT_DB_URL is not set.
    """
    db_url = os.getenv("NL_AGENT_DB_URL")
    if not db_url:
        raise EnvironmentError("NL_AGENT_DB_URL is not set in the environment.")

    conn = None
    try:
        conn = psycopg2.connect(db_url)
        conn.set_session(readonly=True, autocommit=False)

        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            # Enforce query timeout server-side
            cur.execute(f"SET LOCAL statement_timeout = {STATEMENT_TIMEOUT_MS};")
            cur.execute(sql)

            rows = cur.fetchmany(MAX_ROWS)
            return [dict(row) for row in rows]

    except psycopg2.Error as e:
        raise ExecutionError(str(e).strip()) from e

    finally:
        if conn is not None:
            conn.close()


def execute_params(sql: str, params: tuple) -> list[dict]:
    """
    Execute a parameterized SELECT statement as the nl_agent read-only user.

    Unlike execute_sql, this accepts a params tuple that psycopg2 binds safely
    using server-side parameter substitution (%s placeholders). Used by the
    dispute resolver where query shapes are fixed and parameters are user-supplied.

    Args:
        sql:    Parameterized SQL string with %s placeholders.
        params: Tuple of values to bind (e.g. (order_id,)).

    Returns:
        List of row dicts with column names as keys.

    Raises:
        ExecutionError: On any database error.
        EnvironmentError: If NL_AGENT_DB_URL is not set.
    """
    db_url = os.getenv("NL_AGENT_DB_URL")
    if not db_url:
        raise EnvironmentError("NL_AGENT_DB_URL is not set in the environment.")

    conn = None
    try:
        conn = psycopg2.connect(db_url)
        conn.set_session(readonly=True, autocommit=False)

        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(f"SET LOCAL statement_timeout = {STATEMENT_TIMEOUT_MS};")
            cur.execute(sql, params)
            rows = cur.fetchall()
            return [dict(row) for row in rows]

    except psycopg2.Error as e:
        raise ExecutionError(str(e).strip()) from e

    finally:
        if conn is not None:
            conn.close()
