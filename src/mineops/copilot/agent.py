from __future__ import annotations

import json
from time import perf_counter
from typing import Any, Protocol

from openai import OpenAI

from mineops.copilot.models import (
    AgentResult,
    EvidenceRecord,
    Finding,
    InvestigationDraft,
    ProposedActionDraft,
    ToolCallTrace,
)
from mineops.copilot.tools import OperationsTools

SYSTEM_INSTRUCTIONS = """
You are MineOps Operations Copilot. Investigate the user's operational goal by
using the available read-only tools. Ground every finding and proposed action in
returned evidence IDs. Never invent sensor values, device IDs, faults, policies,
or completed actions. Inspect a device's recent history before recommending a
high-risk action. You may propose actions, but you cannot execute operational
changes. Any isolation, shutdown, dispatch, or maintenance-ticket action requires
human approval. Stop after you have enough evidence to answer the goal.
""".strip()


class OperationsAgent(Protocol):
    provider: str
    model: str

    def investigate(self, goal: str, tools: OperationsTools) -> AgentResult: ...


class DeterministicOperationsAgent:
    provider = "local"
    model = "deterministic-risk-v1"

    def investigate(self, goal: str, tools: OperationsTools) -> AgentResult:
        evidence: list[EvidenceRecord] = []
        traces: list[ToolCallTrace] = []
        fleet = self._call_tool(tools, "fleet_risk_snapshot", {}, evidence, traces)
        devices = fleet.data["devices"]
        abnormal = [item for item in devices if item["severity"] != "normal"]

        findings: list[Finding] = []
        actions: list[ProposedActionDraft] = []
        for device in abnormal[:3]:
            device_id = str(device["device_id"])
            history = self._call_tool(
                tools,
                "device_history_summary",
                {"device_id": device_id, "limit": 20},
                evidence,
                traces,
            )
            severity = device["severity"]
            findings.append(
                Finding(
                    title=f"{device_id} requires attention",
                    severity=severity,
                    device_id=device_id,
                    explanation="; ".join(device["reasons"]),
                    evidence_ids=[fleet.evidence_id, history.evidence_id],
                )
            )
            actions.append(
                ProposedActionDraft(
                    action_type=(
                        "isolate_device" if severity == "critical" else "schedule_inspection"
                    ),
                    target=device_id,
                    rationale=(
                        "Protect operators and equipment while the telemetry evidence "
                        "is reviewed by an authorized supervisor."
                    ),
                    risk_level="high" if severity == "critical" else "medium",
                    evidence_ids=[fleet.evidence_id, history.evidence_id],
                )
            )

        if abnormal:
            summary = (
                f"Found {len(abnormal)} abnormal device(s) for goal '{goal}'. "
                "Proposed actions remain blocked until human approval."
            )
        else:
            findings.append(
                Finding(
                    title="No current threshold breach",
                    severity="normal",
                    explanation="All latest device states are within configured thresholds.",
                    evidence_ids=[fleet.evidence_id],
                )
            )
            summary = (
                f"No current fleet anomaly was found for goal '{goal}'. "
                "Continue monitoring; no operational action is proposed."
            )

        return AgentResult(
            summary=summary,
            findings=findings,
            proposed_actions=actions,
            evidence=evidence,
            tool_calls=traces,
        )

    @staticmethod
    def _call_tool(
        tools: OperationsTools,
        name: str,
        arguments: dict[str, Any],
        evidence: list[EvidenceRecord],
        traces: list[ToolCallTrace],
    ) -> EvidenceRecord:
        started = perf_counter()
        try:
            result = tools.call(name, arguments)
        except Exception as exc:
            traces.append(
                ToolCallTrace(
                    tool_name=name,
                    arguments=arguments,
                    status="failed",
                    duration_ms=(perf_counter() - started) * 1000,
                    error=str(exc),
                )
            )
            raise
        evidence.append(result)
        traces.append(
            ToolCallTrace(
                tool_name=name,
                arguments=arguments,
                evidence_id=result.evidence_id,
                status="succeeded",
                duration_ms=(perf_counter() - started) * 1000,
            )
        )
        return result


class OpenAIOperationsAgent:
    provider = "openai"

    def __init__(
        self,
        *,
        api_key: str,
        model: str,
        reasoning_effort: str,
        max_tool_rounds: int,
        client: OpenAI | None = None,
    ) -> None:
        self.model = model
        self._reasoning_effort = reasoning_effort
        self._max_tool_rounds = max_tool_rounds
        self._client = client or OpenAI(api_key=api_key)

    def investigate(self, goal: str, tools: OperationsTools) -> AgentResult:
        evidence: list[EvidenceRecord] = []
        traces: list[ToolCallTrace] = []
        token_totals = {"input": 0, "output": 0, "cached": 0}
        response = self._client.responses.create(
            model=self.model,
            instructions=SYSTEM_INSTRUCTIONS,
            input=goal,
            tools=tools.definitions(),
            reasoning={"effort": self._reasoning_effort},
            text={"verbosity": "low"},
        )
        self._accumulate_usage(response, token_totals)

        tool_rounds = 0
        while True:
            calls = [item for item in response.output if item.type == "function_call"]
            if not calls:
                break
            if tool_rounds >= self._max_tool_rounds:
                raise RuntimeError("copilot exceeded the configured tool-round limit")
            outputs: list[dict[str, str]] = []
            for call in calls:
                arguments = json.loads(call.arguments)
                result = self._call_tool(tools, call.name, arguments, evidence, traces)
                outputs.append(
                    {
                        "type": "function_call_output",
                        "call_id": call.call_id,
                        "output": result.model_dump_json(),
                    }
                )
            response = self._client.responses.create(
                model=self.model,
                instructions=SYSTEM_INSTRUCTIONS,
                previous_response_id=response.id,
                input=outputs,
                tools=tools.definitions(),
                reasoning={"effort": self._reasoning_effort},
                text={"verbosity": "low"},
            )
            self._accumulate_usage(response, token_totals)
            tool_rounds += 1

        parsed = self._client.responses.parse(
            model=self.model,
            instructions=SYSTEM_INSTRUCTIONS,
            previous_response_id=response.id,
            input=(
                "Return the final evidence-grounded investigation. Use only evidence "
                "IDs returned by tools. Proposed actions must not claim execution."
            ),
            text_format=InvestigationDraft,
            reasoning={"effort": self._reasoning_effort},
        )
        self._accumulate_usage(parsed, token_totals)
        if parsed.output_parsed is None:
            raise RuntimeError("copilot did not return a structured investigation")

        draft = parsed.output_parsed
        return AgentResult(
            **draft.model_dump(),
            evidence=evidence,
            tool_calls=traces,
            input_tokens=token_totals["input"],
            output_tokens=token_totals["output"],
            cached_input_tokens=token_totals["cached"],
        )

    @staticmethod
    def _call_tool(
        tools: OperationsTools,
        name: str,
        arguments: dict[str, Any],
        evidence: list[EvidenceRecord],
        traces: list[ToolCallTrace],
    ) -> EvidenceRecord:
        return DeterministicOperationsAgent._call_tool(
            tools,
            name,
            arguments,
            evidence,
            traces,
        )

    @staticmethod
    def _accumulate_usage(response: Any, totals: dict[str, int]) -> None:
        usage = getattr(response, "usage", None)
        if usage is None:
            return
        totals["input"] += int(getattr(usage, "input_tokens", 0) or 0)
        totals["output"] += int(getattr(usage, "output_tokens", 0) or 0)
        details = getattr(usage, "input_tokens_details", None)
        totals["cached"] += int(getattr(details, "cached_tokens", 0) or 0)
