from datetime import UTC, datetime
from uuid import UUID

import pytest

from mineops.models import TelemetryEvent


@pytest.fixture
def event() -> TelemetryEvent:
    return TelemetryEvent(
        event_id=UUID("00000000-0000-0000-0000-000000000001"),
        device_id="haul-truck-001",
        sequence=1,
        observed_at=datetime(2026, 6, 11, 6, 0, tzinfo=UTC),
        latitude=-22.295,
        longitude=118.610,
        speed_kph=32.5,
        engine_temp_c=88.0,
        vibration_mms=3.2,
        payload_t=220.0,
        fuel_pct=91.0,
    )
