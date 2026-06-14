from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, Field

Severity = Literal["normal", "warning", "critical"]
ActionRisk = Literal["low", "medium", "high"]
ActionStatus = Literal["proposed", "approved", "rejected"]


class InvestigationRequest(BaseModel):
    goal: str = Field(min_length=5, max_length=1000)


class EvidenceRecord(BaseModel):
    evidence_id: str
    tool_name: str
    summary: str
    data: dict[str, Any]


class ToolCallTrace(BaseModel):
    call_id: UUID = Field(default_factory=uuid4)
    tool_name: str
    arguments: dict[str, Any]
    evidence_id: str | None = None
    status: Literal["succeeded", "failed"]
    duration_ms: float = Field(ge=0)
    error: str | None = None


class Finding(BaseModel):
    title: str
    severity: Severity
    explanation: str
    device_id: str | None = None
    evidence_ids: list[str] = Field(default_factory=list)


class ProposedActionDraft(BaseModel):
    action_type: str
    target: str
    rationale: str
    risk_level: ActionRisk
    evidence_ids: list[str] = Field(default_factory=list)


class ProposedAction(ProposedActionDraft):
    action_id: UUID = Field(default_factory=uuid4)
    requires_approval: bool = True
    status: ActionStatus = "proposed"
    reviewed_by: str | None = None
    reviewed_at: datetime | None = None


class InvestigationDraft(BaseModel):
    summary: str
    findings: list[Finding]
    proposed_actions: list[ProposedActionDraft]


class AgentResult(InvestigationDraft):
    evidence: list[EvidenceRecord]
    tool_calls: list[ToolCallTrace]
    input_tokens: int | None = None
    output_tokens: int | None = None
    cached_input_tokens: int | None = None


class InvestigationReport(BaseModel):
    run_id: UUID = Field(default_factory=uuid4)
    goal: str
    status: Literal["completed"] = "completed"
    provider: str
    model: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    latency_ms: float = Field(ge=0)
    summary: str
    findings: list[Finding]
    evidence: list[EvidenceRecord]
    proposed_actions: list[ProposedAction]
    tool_calls: list[ToolCallTrace]
    input_tokens: int | None = None
    output_tokens: int | None = None
    cached_input_tokens: int | None = None


class ActionDecisionRequest(BaseModel):
    decision: Literal["approve", "reject"]
    reviewer: str = Field(min_length=2, max_length=100)


class ActionDecisionResponse(BaseModel):
    run_id: UUID
    action: ProposedAction
