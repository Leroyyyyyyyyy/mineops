import pytest
from fastapi.testclient import TestClient

from mineops.api import create_app
from mineops.config import Settings
from mineops.copilot.models import AgentResult, Finding
from mineops.copilot.service import CopilotService
from mineops.models import TelemetryEvent
from mineops.repository import InMemoryTelemetryRepository


def test_copilot_investigates_with_evidence_and_requires_approval(
    event: TelemetryEvent,
) -> None:
    repository = InMemoryTelemetryRepository()
    repository.save(
        event.model_copy(
            update={
                "engine_temp_c": 126.0,
                "fault_code": "ENG_TEMP_HIGH",
            }
        )
    )
    app = create_app(
        settings=Settings(profile="demo", demo_autostart=False),
        repository=repository,
    )

    with TestClient(app) as client:
        response = client.post(
            "/api/v1/copilot/investigations",
            json={"goal": "Find unsafe equipment and recommend the next action."},
        )
        assert response.status_code == 201
        report = response.json()
        assert report["provider"] == "local"
        assert report["findings"][0]["severity"] == "critical"
        assert report["findings"][0]["device_id"] == event.device_id
        assert len(report["evidence"]) == 2
        assert {trace["tool_name"] for trace in report["tool_calls"]} == {
            "fleet_risk_snapshot",
            "device_history_summary",
        }

        action = report["proposed_actions"][0]
        assert action["action_type"] == "isolate_device"
        assert action["requires_approval"] is True
        assert action["status"] == "proposed"

        decision = client.post(
            f"/api/v1/copilot/actions/{action['action_id']}/decision",
            json={"decision": "approve", "reviewer": "shift-supervisor"},
        )
        assert decision.status_code == 200
        assert decision.json()["action"]["status"] == "approved"

        repeated = client.post(
            f"/api/v1/copilot/actions/{action['action_id']}/decision",
            json={"decision": "reject", "reviewer": "second-reviewer"},
        )
        assert repeated.status_code == 409


def test_copilot_does_not_propose_action_for_normal_fleet(
    event: TelemetryEvent,
) -> None:
    repository = InMemoryTelemetryRepository()
    repository.save(event)
    app = create_app(
        settings=Settings(profile="demo", demo_autostart=False),
        repository=repository,
    )

    with TestClient(app) as client:
        response = client.post(
            "/api/v1/copilot/investigations",
            json={"goal": "Check whether the current fleet needs intervention."},
        )

    assert response.status_code == 201
    report = response.json()
    assert report["findings"][0]["severity"] == "normal"
    assert report["proposed_actions"] == []


def test_copilot_rejects_fabricated_evidence(event: TelemetryEvent) -> None:
    class FabricatingAgent:
        provider = "test"
        model = "fabricating-agent"

        def investigate(self, goal, tools) -> AgentResult:
            return AgentResult(
                summary="Invented conclusion",
                findings=[
                    Finding(
                        title="Unsupported finding",
                        severity="critical",
                        explanation="No tool produced this evidence.",
                        evidence_ids=["invented-evidence"],
                    )
                ],
                proposed_actions=[],
                evidence=[],
                tool_calls=[],
            )

    repository = InMemoryTelemetryRepository()
    repository.save(event)
    service = CopilotService(repository, FabricatingAgent())

    with pytest.raises(RuntimeError, match="unknown evidence"):
        service.investigate("Find unsafe equipment.")
