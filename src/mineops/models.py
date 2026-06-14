from datetime import datetime
from typing import Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


class TelemetryEvent(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: int = Field(default=1, ge=1)
    event_id: UUID
    device_id: str = Field(pattern=r"^[a-z0-9][a-z0-9_-]{2,63}$")
    sequence: int = Field(ge=0)
    observed_at: datetime
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    speed_kph: float = Field(ge=0, le=150)
    engine_temp_c: float = Field(ge=-50, le=250)
    vibration_mms: float = Field(ge=0, le=100)
    payload_t: float = Field(ge=0, le=500)
    fuel_pct: float = Field(ge=0, le=100)
    fault_code: str | None = Field(default=None, max_length=32)

    @model_validator(mode="after")
    def require_timezone(self) -> Self:
        if self.observed_at.tzinfo is None or self.observed_at.utcoffset() is None:
            raise ValueError("observed_at must include a timezone")
        return self


class DeviceSnapshot(BaseModel):
    device_id: str
    sequence: int
    observed_at: datetime
    latitude: float
    longitude: float
    speed_kph: float
    engine_temp_c: float
    vibration_mms: float
    payload_t: float
    fuel_pct: float
    fault_code: str | None

    @classmethod
    def from_event(cls, event: TelemetryEvent) -> "DeviceSnapshot":
        return cls(**event.model_dump(exclude={"schema_version", "event_id"}))


class IngestResult(BaseModel):
    inserted: bool
    event_id: UUID
