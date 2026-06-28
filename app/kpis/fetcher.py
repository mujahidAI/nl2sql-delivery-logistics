"""
KPI Fetcher — runs all fleet KPI queries and returns a flat dict.

No LLM calls. All queries are fixed aggregates via execute_params.
"""

from app.kpis import queries as Q
from app.pipeline.db_executor import execute_params


def fetch_kpis() -> dict:
    """
    Run all 4 KPI queries and return a flat dict with the results.

    Returns:
        dict with keys:
            fleet_success_rate_this_week  (float | None)  0–1
            fleet_success_rate_last_week  (float | None)  0–1
            avg_attempts                  (float | None)
            incident_rate                 (float | None)  0–1
            cod_collection_rate           (float | None)  0–1
    """
    result: dict = {
        "fleet_success_rate_this_week": None,
        "fleet_success_rate_last_week": None,
        "avg_attempts": None,
        "incident_rate": None,
        "cod_collection_rate": None,
    }

    # ── Fleet success rate ─────────────────────────────────────────────────────
    rows = execute_params(Q.FLEET_SUCCESS_RATE, ())
    for row in rows:
        period = row["period"]
        total = row["total"] or 0
        delivered = row["delivered"] or 0
        rate = round(delivered / total, 4) if total else None
        if period == "this_week":
            result["fleet_success_rate_this_week"] = rate
        elif period == "last_week":
            result["fleet_success_rate_last_week"] = rate

    # ── Average attempts ───────────────────────────────────────────────────────
    rows = execute_params(Q.AVG_ATTEMPTS, ())
    if rows and rows[0]["avg_attempts"] is not None:
        result["avg_attempts"] = float(rows[0]["avg_attempts"])

    # ── Incident rate ──────────────────────────────────────────────────────────
    rows = execute_params(Q.INCIDENT_RATE, ())
    if rows and rows[0]["incident_rate"] is not None:
        result["incident_rate"] = round(float(rows[0]["incident_rate"]), 4)

    # ── COD collection rate ────────────────────────────────────────────────────
    rows = execute_params(Q.COD_COLLECTION_RATE, ())
    if rows and rows[0]["cod_collection_rate"] is not None:
        result["cod_collection_rate"] = round(float(rows[0]["cod_collection_rate"]), 4)

    return result
