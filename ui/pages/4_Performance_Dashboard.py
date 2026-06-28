import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import requests
import streamlit as st
from config import API_BASE_URL

st.set_page_config(page_title="Performance Dashboard", page_icon="📊", layout="wide")
st.title("📊 Fleet Performance Dashboard")
st.caption("Live fleet-wide KPIs — updated on every page load. No LLM calls.")

st.divider()

# ── Fetch KPIs ─────────────────────────────────────────────────────────────────
try:
    resp = requests.get(f"{API_BASE_URL}/kpis", timeout=15)
    resp.raise_for_status()
    data = resp.json()
except Exception as exc:
    st.error(f"Could not load KPIs: {exc}")
    st.stop()


# ── Helper ─────────────────────────────────────────────────────────────────────
def _pct(value: float | None) -> str:
    return f"{value * 100:.1f} %" if value is not None else "N/A"


def _delta_pct(this_week: float | None, last_week: float | None) -> float | None:
    if this_week is None or last_week is None:
        return None
    return round((this_week - last_week) * 100, 2)


# ── KPI row ────────────────────────────────────────────────────────────────────
col1, col2, col3, col4 = st.columns(4)

this_week = data.get("fleet_success_rate_this_week")
last_week = data.get("fleet_success_rate_last_week")
delta = _delta_pct(this_week, last_week)

with col1:
    st.metric(
        label="Fleet Success Rate (this week)",
        value=_pct(this_week),
        delta=f"{delta:+.2f} pp vs last week" if delta is not None else None,
        delta_color="normal",
    )

with col2:
    avg = data.get("avg_attempts")
    st.metric(
        label="Avg Delivery Attempts",
        value=f"{avg:.2f}" if avg is not None else "N/A",
    )

with col3:
    st.metric(
        label="Incident Rate",
        value=_pct(data.get("incident_rate")),
    )

with col4:
    st.metric(
        label="COD Collection Rate",
        value=_pct(data.get("cod_collection_rate")),
    )
