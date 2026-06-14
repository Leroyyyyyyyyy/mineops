from datetime import timedelta
from uuid import uuid4

import pytest

from mineops.copilot.agent import DeterministicOperationsAgent
from mineops.copilot.tools import OperationsTools
from mineops.models import TelemetryEvent
from mineops.repository import InMemoryTelemetryRepository


@pytest.mark.parametrize(
    ("updates", "expected_severity", "expected_action"),
    [
        (
            {"engine_temp_c": 123.0, "fault_code": "ENG_TEMP_HIGH"},
            "critical",
            "isolate_device",
        ),
        (
            {"vibration_mms": 9.5},
            "warning",
            "schedule_inspection",
        ),
        ({}, "normal", None),
    ],
)
def test_copilot_regression_scenarios(
    event: TelemetryEvent,
    updates: dict[str, object],
    expected_severity: str,
    expected_action: str | None,
) -> None:
    repository = InMemoryTelemetryRepository()
    for sequence in range(1, 4):
        repository.save(
            event.model_copy(
                update={
                    "event_id": uuid4(),
                    "sequence": sequence,
                    "observed_at": event.observed_at + timedelta(seconds=sequence),
                    **updates,
                }
            )
        )

    result = DeterministicOperationsAgent().investigate(
        "Identify unsafe equipment and propose a grounded response.",
        OperationsTools(repository),
    )

    assert result.findings[0].severity == expected_severity
    assert all(finding.evidence_ids for finding in result.findings)
    if expected_action is None:
        assert result.proposed_actions == []
    else:
        assert result.proposed_actions[0].action_type == expected_action
        assert result.proposed_actions[0].evidence_ids
