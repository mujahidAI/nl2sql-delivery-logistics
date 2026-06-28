"""
FastAPI layer — thin HTTP wrapper around the LangGraph pipelines.

Endpoints:
    GET  /health      — liveness check
    POST /query       — NL-to-SQL analytics pipeline
    POST /dispute     — Customer dispute resolver pipeline
    GET  /kpis        — Fleet performance KPIs (fixed queries, no LLM)
    POST /investigate — Multi-agent investigation (supervisor + tools, ReAct)
    POST /investigate/resume — Resume a paused investigation with a human decision
"""

from fastapi import FastAPI, HTTPException

from app.graph import graph
from app.dispute.graph import dispute_graph
from app.models import (
    QueryRequest,
    QueryResponse,
    DisputeRequest,
    DisputeResponse,
    KpiResponse,
    InvestigateRequest,
    InvestigateResponse,
    ResumeRequest,
)
from app.session import new_session, get_history, append_turn
from app.kpis.fetcher import fetch_kpis
from app.orchestrator.graph import start_investigation, resume_investigation
from app.memory.store import new_investigation

app = FastAPI(title="NL-to-SQL API", version="1.0.0")


# ── Endpoints ─────────────────────────────────────────────────────────────────


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/kpis", response_model=KpiResponse)
def kpis():
    return fetch_kpis()


@app.post("/query", response_model=QueryResponse)
def query(request: QueryRequest):
    if request.conversation_id is None:
        session_id = new_session()
        history = []
    else:
        history = get_history(request.conversation_id)
        if history is None:
            raise HTTPException(status_code=400, detail="Unknown conversation_id")
        session_id = request.conversation_id

    result = graph.invoke(
        {
            "question": request.question,
            "conversation_history": history,
        }
    )

    if result.get("status") == "success":
        append_turn(
            session_id,
            question=request.question,
            sql=result.get("validated_sql") or result.get("generated_sql", ""),
            answer=result.get("analysis", ""),
        )

    return QueryResponse(
        status=result.get("status", "success"),
        rows=result.get("scrubbed_results", []),
        row_count=len(result.get("scrubbed_results", [])),
        sql=result.get("validated_sql") or result.get("generated_sql"),
        analysis=result.get("analysis"),
        error_reason=result.get("error_reason"),
        conversation_id=session_id,
    )


# ── Dispute resolver ──────────────────────────────────────────────────────────


@app.post("/dispute", response_model=DisputeResponse)
def dispute(request: DisputeRequest):
    result = dispute_graph.invoke({"raw_input": request.text})

    return DisputeResponse(
        status=result.get("status", "success"),
        order_id=result.get("order_id"),
        case_summary=result.get("case_summary"),
        response_draft=result.get("response_draft"),
        error_reason=result.get("error_reason"),
    )


# ── Investigation orchestrator ─────────────────────────────────────────────────


@app.post("/investigate", response_model=InvestigateResponse)
def investigate(request: InvestigateRequest):
    investigation_id = new_investigation()

    result = start_investigation(
        investigation_id=investigation_id,
        goal=request.goal,
        max_iterations=request.max_iterations,
        max_critic_loops=request.max_critic_loops,
    )

    return InvestigateResponse(**result)


@app.post("/investigate/resume", response_model=InvestigateResponse)
def investigate_resume(request: ResumeRequest):
    try:
        result = resume_investigation(
            investigation_id=request.investigation_id,
            decision=request.decision,
            note=request.note or "",
        )
    except KeyError:
        raise HTTPException(
            status_code=404,
            detail="No paused investigation found for that investigation_id.",
        )

    return InvestigateResponse(**result)
