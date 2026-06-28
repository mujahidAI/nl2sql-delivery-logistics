from pydantic import BaseModel, Field


class QueryRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=500)
    conversation_id: str | None = None


class QueryResponse(BaseModel):
    status: str
    rows: list[dict]
    row_count: int
    sql: str | None = None
    analysis: str | None = None
    error_reason: str | None = None
    conversation_id: str


class DisputeRequest(BaseModel):
    text: str = Field(
        ...,
        min_length=1,
        max_length=1000,
        description="Order ID, '#NNN', or free-text complaint from a CS rep.",
    )


class DisputeResponse(BaseModel):
    status: str
    order_id: int | None = None
    case_summary: str | None = None
    response_draft: str | None = None
    error_reason: str | None = None


class KpiResponse(BaseModel):
    fleet_success_rate_this_week: float | None = None
    fleet_success_rate_last_week: float | None = None
    avg_attempts: float | None = None
    incident_rate: float | None = None
    cod_collection_rate: float | None = None


class InvestigateRequest(BaseModel):
    goal: str = Field(..., min_length=1, max_length=1000)
    max_iterations: int = Field(default=6, ge=1, le=12)
    max_critic_loops: int = Field(default=2, ge=0, le=4)


class InvestigateResponse(BaseModel):
    status: str
    goal: str
    investigation_id: str | None = None
    final_report: str | None = None
    evidence: list[dict] = Field(default_factory=list)
    charts: list[dict] = Field(default_factory=list)
    iterations: int = 0
    requires_approval: bool = False
    hitl_status: str | None = None
    pending_action: dict | None = None
    error_reason: str | None = None


class ResumeRequest(BaseModel):
    investigation_id: str = Field(..., min_length=1)
    decision: str = Field(..., pattern="^(approve|reject|edit)$")
    note: str | None = None
