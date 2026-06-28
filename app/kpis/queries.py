"""
KPI SQL queries — fleet-wide aggregates, no parameters, no LLM.

All queries use updated_at on deliveries as the time dimension.
"""

# ── Fleet success rate — this week vs last week ────────────────────────────────
# Returns two rows: one for 'this_week', one for 'last_week'
FLEET_SUCCESS_RATE = """
SELECT
    CASE
        WHEN updated_at >= date_trunc('week', CURRENT_DATE) THEN 'this_week'
        ELSE 'last_week'
    END AS period,
    COUNT(*) AS total,
    COUNT(*) FILTER (WHERE status = 'delivered') AS delivered
FROM deliveries
WHERE updated_at >= date_trunc('week', CURRENT_DATE - INTERVAL '7 days')
GROUP BY period
"""

# ── Average delivery attempts — fleet-wide ─────────────────────────────────────
AVG_ATTEMPTS = """
SELECT ROUND(AVG(attempts)::numeric, 2) AS avg_attempts
FROM deliveries
"""

# ── Incident rate — incidents per delivery ─────────────────────────────────────
INCIDENT_RATE = """
SELECT
    COUNT(i.incident_id)::float / NULLIF(COUNT(d.delivery_id), 0) AS incident_rate
FROM deliveries d
LEFT JOIN incidents i ON i.delivery_id = d.delivery_id
"""

# ── COD collection rate — paid COD / total COD orders ─────────────────────────
COD_COLLECTION_RATE = """
SELECT
    COUNT(*) FILTER (WHERE cod_amount > 0)::float
    / NULLIF(COUNT(*) FILTER (WHERE payment_method = 'COD'), 0) AS cod_collection_rate
FROM financials
"""
