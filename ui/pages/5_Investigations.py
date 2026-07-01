import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import requests
import streamlit as st
from config import API_BASE_URL

st.set_page_config(page_title="Investigations", page_icon="🔍", layout="wide")
st.title("🔍 Multi-Agent Investigations")
st.caption(
    "Ask a complex operational question. The system plans, gathers evidence across "
    "multiple tools, reflects on completeness, and — for consequential decisions — "
    "pauses for your approval before producing a report."
)

# ── Session state ──────────────────────────────────────────────────────────────
for _key, _default in {
    "inv_result": None,
    "inv_error": None,
    "inv_pending": False,
    "inv_id": None,
    "inv_goal": "",
}.items():
    if _key not in st.session_state:
        st.session_state[_key] = _default


def _reset():
    st.session_state.inv_result = None
    st.session_state.inv_error = None
    st.session_state.inv_pending = False
    st.session_state.inv_id = None
    st.session_state.inv_goal = ""


def _post(url: str, payload: dict, timeout: int = 120) -> dict:
    r = requests.post(url, json=payload, timeout=timeout)
    r.raise_for_status()
    return r.json()


# ── Rendering helpers ─────────────────────────────────────────────────────────


def _render_evidence(evidence: list[dict]):
    if not evidence:
        return
    with st.expander(f"Evidence trail — {len(evidence)} step(s)", expanded=False):
        for item in evidence:
            step = item.get("step", "?")
            tool = item.get("tool", "?")
            ok = item.get("ok", False)
            icon = "✅" if ok else "❌"
            thought = item.get("thought", "")
            st.markdown(f"**Step {step} — `{tool}`** {icon}")
            if thought:
                st.caption(f"Thought: {thought}")
            if not ok and item.get("error"):
                st.error(item["error"])
            elif ok and item.get("data"):
                data = item["data"]
                if tool == "kpis" and isinstance(data, dict):
                    cols = st.columns(len(data))
                    for col, (k, v) in zip(cols, data.items()):
                        col.metric(
                            k.replace("_", " ").title(),
                            f"{v}" if v is not None else "N/A",
                        )
                elif tool == "chart":
                    pass  # rendered in the charts section
                elif tool == "policy" and isinstance(data, dict):
                    for pol in data.get("policies", []):
                        st.markdown(f"**{pol.get('title', pol.get('id', ''))}**")
                        text = pol.get("text", "")
                        st.caption(text[:300] + ("…" if len(text) > 300 else ""))
                else:
                    st.json(data, expanded=False)
            st.markdown("---")


def _render_charts(charts: list[dict]):
    if not charts:
        return
    st.markdown("#### Charts")
    for spec in charts:
        st.vega_lite_chart(spec, use_container_width=True)


def _render_result(result: dict):
    status = result.get("status", "")

    if status == "success":
        st.success("Investigation complete", icon="✅")
    elif status == "rejected":
        st.info("Investigation was rejected by reviewer.", icon="🚫")
    elif status == "planning_failed":
        st.error("The supervisor failed to plan the investigation.", icon="🛑")
    else:
        st.warning(f"Status: `{status}`")

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Status", status.replace("_", " ").title())
    col2.metric("Tool steps", result.get("iterations", 0))
    col3.metric(
        "HITL",
        (result.get("hitl_status") or "none").replace("_", " ").title(),
    )
    col4.metric("Charts", len(result.get("charts", [])))

    st.markdown("")

    if result.get("error_reason"):
        st.error(result["error_reason"])

    if result.get("final_report"):
        st.markdown("#### Executive Report")
        st.markdown(result["final_report"])

    _render_charts(result.get("charts", []))
    _render_evidence(result.get("evidence", []))

    if result.get("investigation_id"):
        st.caption(f"Investigation ID: `{result['investigation_id']}`")


# ── Phase 1: goal input ───────────────────────────────────────────────────────
if not st.session_state.inv_pending:
    with st.form("inv_form", clear_on_submit=False):
        goal_input = st.text_area(
            "Investigation goal",
            placeholder=(
                "e.g. A customer demands a refund for order 1 — investigate and recommend.\n"
                "e.g. Which zones have the worst failure rates? Visualize as a bar chart.\n"
                "e.g. Give me a fleet health snapshot."
            ),
            height=130,
        )

        with st.expander("Advanced options"):
            max_iterations = st.slider(
                "Max tool steps", min_value=1, max_value=12, value=6
            )
            max_critic_loops = st.slider(
                "Max critic re-plans", min_value=0, max_value=4, value=2
            )

        col_sub, col_clr = st.columns([1, 1])
        with col_sub:
            submitted = st.form_submit_button(
                "Run Investigation", use_container_width=True, type="primary"
            )
        with col_clr:
            cleared = st.form_submit_button(
                "Clear", use_container_width=True, type="secondary"
            )

    if cleared:
        _reset()
        st.rerun()

    if submitted:
        if not goal_input.strip():
            st.warning("Please enter a goal.")
        else:
            _reset()
            st.session_state.inv_goal = goal_input.strip()
            with st.spinner("Investigating… this may take up to 60 seconds."):
                try:
                    data = _post(
                        f"{API_BASE_URL}/investigate",
                        {
                            "goal": goal_input.strip(),
                            "max_iterations": max_iterations,
                            "max_critic_loops": max_critic_loops,
                        },
                    )
                    st.session_state.inv_result = data
                    if data.get("status") == "awaiting_approval":
                        st.session_state.inv_pending = True
                        st.session_state.inv_id = data["investigation_id"]
                except requests.exceptions.ConnectionError:
                    st.session_state.inv_error = (
                        "Cannot connect to the backend. "
                        "Is the FastAPI server running on port 8080?"
                    )
                except requests.exceptions.Timeout:
                    st.session_state.inv_error = "Request timed out."
                except requests.exceptions.HTTPError as exc:
                    st.session_state.inv_error = (
                        f"HTTP {exc.response.status_code}: {exc.response.text}"
                    )
                except Exception as exc:
                    st.session_state.inv_error = str(exc)
            st.rerun()

# ── Phase 2: human-in-the-loop approval gate ─────────────────────────────────
if st.session_state.inv_pending and st.session_state.inv_result:
    result = st.session_state.inv_result
    pending = result.get("pending_action", {})

    st.warning(
        "**Approval required before the report is generated.**  \n"
        "Review the evidence below, then approve or reject.",
        icon="⏸️",
    )

    st.markdown("#### What the system found")
    col1, col2, col3 = st.columns(3)
    col1.metric("Action type", pending.get("type", "report").title())
    col2.metric("Evidence steps", pending.get("evidence_count", 0))
    col3.metric(
        "Tools used",
        ", ".join(t for t in pending.get("tools_used", []) if t) or "—",
    )

    # Show the dispute case summary prominently so reviewers don't need
    # to expand the evidence trail to understand the finding.
    case_summary = pending.get("case_summary")
    if case_summary:
        st.markdown("**Case summary**")
        st.info(case_summary)
    else:
        summary = pending.get("summary", "")
        if summary:
            st.caption(summary)

    # Automated recommendation block
    rec = pending.get("recommendation", "")
    rec_reason = pending.get("recommendation_reason", "")
    rec_confidence = pending.get("recommendation_confidence", "")
    rec_risk = pending.get("recommendation_risk", "")
    if rec:
        rec_upper = rec.upper()
        if rec_upper == "APPROVE":
            rec_color = st.success
            rec_icon = "✅"
        elif rec_upper == "REJECT":
            rec_color = st.error
            rec_icon = "❌"
        else:
            rec_color = st.warning
            rec_icon = "⚠️"

        st.markdown("**System recommendation**")
        rec_color(
            f"{rec_icon} **{rec_upper}**"
            + (f" _(confidence: {rec_confidence})_" if rec_confidence else "")
            + (f"\n\n{rec_reason}" if rec_reason else "")
            + (f"\n\n_Risk of opposite decision: {rec_risk}_" if rec_risk else "")
        )

    # Expand the evidence trail by default at the approval gate so the
    # reviewer can see the full finding without an extra click.
    evidence = result.get("evidence", [])
    if evidence:
        with st.expander(f"Evidence trail — {len(evidence)} step(s)", expanded=True):
            for item in evidence:
                step = item.get("step", "?")
                tool = item.get("tool", "?")
                ok = item.get("ok", False)
                icon = "✅" if ok else "❌"
                thought = item.get("thought", "")
                st.markdown(f"**Step {step} — `{tool}`** {icon}")
                if thought:
                    st.caption(f"Thought: {thought}")
                if not ok and item.get("error"):
                    st.error(item["error"])
                elif ok and item.get("data"):
                    data = item["data"]
                    if tool == "kpis" and isinstance(data, dict):
                        cols = st.columns(len(data))
                        for col, (k, v) in zip(cols, data.items()):
                            col.metric(k.replace("_", " ").title(), f"{v}" if v is not None else "N/A")
                    elif tool == "chart":
                        pass
                    elif tool == "dispute" and isinstance(data, dict):
                        if data.get("case_summary"):
                            st.markdown("**Internal case summary:**")
                            st.markdown(data["case_summary"])
                        if data.get("response_draft"):
                            st.markdown("**Suggested customer response:**")
                            st.markdown(f'> {data["response_draft"]}')
                    elif tool == "policy" and isinstance(data, dict):
                        for pol in data.get("policies", []):
                            st.markdown(f"**{pol.get('title', pol.get('id', ''))}**")
                            text = pol.get("text", "")
                            st.caption(text[:300] + ("…" if len(text) > 300 else ""))
                    else:
                        st.json(data, expanded=False)
                st.markdown("---")

    st.markdown("---")
    st.markdown("#### Your decision")
    note = st.text_input(
        "Optional note (recorded in audit log)",
        placeholder="e.g. Customer is a VIP — offer goodwill refund",
    )

    col_a, col_r, col_c = st.columns([1, 1, 2])
    with col_a:
        approve_clicked = st.button(
            "✅ Approve", use_container_width=True, type="primary"
        )
    with col_r:
        reject_clicked = st.button("❌ Reject", use_container_width=True)
    with col_c:
        if st.button("🔄 Start Over", use_container_width=True, type="secondary"):
            _reset()
            st.rerun()

    if approve_clicked or reject_clicked:
        decision = "approve" if approve_clicked else "reject"
        label = "Generating report…" if decision == "approve" else "Recording rejection…"
        with st.spinner(label):
            try:
                data = _post(
                    f"{API_BASE_URL}/investigate/resume",
                    {
                        "investigation_id": st.session_state.inv_id,
                        "decision": decision,
                        "note": note,
                    },
                )
                st.session_state.inv_result = data
                st.session_state.inv_pending = False
            except Exception as exc:
                st.session_state.inv_error = str(exc)
                st.session_state.inv_pending = False
        st.rerun()

    st.stop()

# ── Phase 3: final result ─────────────────────────────────────────────────────
st.markdown("---")

if st.session_state.inv_error:
    st.error(st.session_state.inv_error)

elif st.session_state.inv_result and not st.session_state.inv_pending:
    _render_result(st.session_state.inv_result)
    st.markdown("")
    if st.button("New Investigation", type="secondary"):
        _reset()
        st.rerun()
