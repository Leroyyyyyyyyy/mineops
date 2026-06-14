from __future__ import annotations

from datetime import UTC, datetime
from threading import Lock
from time import perf_counter
from uuid import UUID

from mineops.config import Settings
from mineops.copilot.agent import (
    DeterministicOperationsAgent,
    OpenAIOperationsAgent,
    OperationsAgent,
)
from mineops.copilot.models import (
    ActionDecisionRequest,
    ActionDecisionResponse,
    InvestigationReport,
    ProposedAction,
)
from mineops.copilot.tools import OperationsTools
from mineops.repository import TelemetryRepository


def create_operations_agent(settings: Settings) -> OperationsAgent:
    if settings.copilot_provider == "deterministic":
        return DeterministicOperationsAgent()
    if not settings.openai_api_key:
        raise ValueError(
            "MINEOPS_OPENAI_API_KEY is required when MINEOPS_COPILOT_PROVIDER=openai"
        )
    return OpenAIOperationsAgent(
        api_key=settings.openai_api_key,
        model=settings.openai_model,
        reasoning_effort=settings.openai_reasoning_effort,
        max_tool_rounds=settings.copilot_max_tool_rounds,
    )


class CopilotService:
    def __init__(
        self,
        repository: TelemetryRepository,
        agent: OperationsAgent,
    ) -> None:
        self._tools = OperationsTools(repository)
        self._agent = agent
        self._runs: dict[UUID, InvestigationReport] = {}
        self._lock = Lock()

    def investigate(self, goal: str) -> InvestigationReport:
        started = perf_counter()
        result = self._agent.investigate(goal, self._tools)
        self._validate_evidence_references(result)
        report = InvestigationReport(
            goal=goal,
            provider=self._agent.provider,
            model=self._agent.model,
            latency_ms=(perf_counter() - started) * 1000,
            summary=result.summary,
            findings=result.findings,
            evidence=result.evidence,
            proposed_actions=[
                ProposedAction(**action.model_dump()) for action in result.proposed_actions
            ],
            tool_calls=result.tool_calls,
            input_tokens=result.input_tokens,
            output_tokens=result.output_tokens,
            cached_input_tokens=result.cached_input_tokens,
        )
        with self._lock:
            self._runs[report.run_id] = report
        return report

    def get_run(self, run_id: UUID) -> InvestigationReport:
        with self._lock:
            report = self._runs.get(run_id)
        if report is None:
            raise KeyError(run_id)
        return report

    def decide_action(
        self,
        action_id: UUID,
        decision: ActionDecisionRequest,
    ) -> ActionDecisionResponse:
        with self._lock:
            for run_id, report in self._runs.items():
                for action in report.proposed_actions:
                    if action.action_id != action_id:
                        continue
                    if action.status != "proposed":
                        raise ValueError("action has already been reviewed")
                    action.status = (
                        "approved" if decision.decision == "approve" else "rejected"
                    )
                    action.reviewed_by = decision.reviewer
                    action.reviewed_at = datetime.now(UTC)
                    return ActionDecisionResponse(run_id=run_id, action=action)
        raise KeyError(action_id)

    @staticmethod
    def _validate_evidence_references(result) -> None:
        known_ids = {item.evidence_id for item in result.evidence}
        referenced_ids = {
            evidence_id
            for finding in result.findings
            for evidence_id in finding.evidence_ids
        }
        referenced_ids.update(
            evidence_id
            for action in result.proposed_actions
            for evidence_id in action.evidence_ids
        )
        unknown_ids = referenced_ids - known_ids
        if unknown_ids:
            unknown = ", ".join(sorted(unknown_ids))
            raise RuntimeError(f"copilot referenced unknown evidence IDs: {unknown}")

        for action in result.proposed_actions:
            if not action.evidence_ids:
                raise RuntimeError("copilot proposed an action without evidence")
            if (
                action.action_type == "isolate_device"
                and f"device-history:{action.target}" not in action.evidence_ids
            ):
                raise RuntimeError(
                    "device isolation requires recent device-history evidence"
                )
