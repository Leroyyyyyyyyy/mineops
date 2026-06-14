from datetime import datetime

import pytest
from pydantic import ValidationError

from mineops.models import TelemetryEvent


def test_event_requires_timezone(event: TelemetryEvent) -> None:
    payload = event.model_dump()
    payload["observed_at"] = datetime(2026, 6, 11, 6, 0)

    with pytest.raises(ValidationError, match="timezone"):
        TelemetryEvent.model_validate(payload)


def test_event_rejects_unknown_fields(event: TelemetryEvent) -> None:
    payload = event.model_dump()
    payload["unexpected"] = "value"

    with pytest.raises(ValidationError):
        TelemetryEvent.model_validate(payload)
