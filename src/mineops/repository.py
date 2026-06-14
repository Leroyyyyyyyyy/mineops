from __future__ import annotations

from importlib.resources import files
from threading import Lock
from typing import Protocol

from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool

from mineops.models import DeviceSnapshot, TelemetryEvent


class TelemetryRepository(Protocol):
    def initialize(self) -> None: ...

    def close(self) -> None: ...

    def save(self, event: TelemetryEvent) -> bool: ...

    def list_latest(self) -> list[DeviceSnapshot]: ...

    def history(self, device_id: str, limit: int) -> list[TelemetryEvent]: ...

    def event_count(self) -> int: ...


class InMemoryTelemetryRepository:
    def __init__(self) -> None:
        self._events: dict[str, TelemetryEvent] = {}
        self._latest: dict[str, TelemetryEvent] = {}
        self._lock = Lock()

    def initialize(self) -> None:
        return None

    def close(self) -> None:
        return None

    def save(self, event: TelemetryEvent) -> bool:
        event_key = str(event.event_id)
        with self._lock:
            if event_key in self._events:
                return False
            self._events[event_key] = event
            current = self._latest.get(event.device_id)
            if current is None or (event.observed_at, event.sequence) >= (
                current.observed_at,
                current.sequence,
            ):
                self._latest[event.device_id] = event
            return True

    def list_latest(self) -> list[DeviceSnapshot]:
        with self._lock:
            events = sorted(self._latest.values(), key=lambda item: item.device_id)
            return [DeviceSnapshot.from_event(event) for event in events]

    def history(self, device_id: str, limit: int) -> list[TelemetryEvent]:
        with self._lock:
            events = [event for event in self._events.values() if event.device_id == device_id]
            events.sort(key=lambda item: (item.observed_at, item.sequence), reverse=True)
            return events[:limit]

    def event_count(self) -> int:
        with self._lock:
            return len(self._events)


class PostgresTelemetryRepository:
    def __init__(self, database_url: str) -> None:
        self._database_url = database_url
        self._pool: ConnectionPool | None = None

    @property
    def pool(self) -> ConnectionPool:
        if self._pool is None:
            raise RuntimeError("repository has not been initialized")
        return self._pool

    def initialize(self) -> None:
        self._pool = ConnectionPool(conninfo=self._database_url, min_size=1, max_size=8)
        schema = files("mineops.db").joinpath("schema.sql").read_text(encoding="utf-8")
        with self.pool.connection() as connection:
            connection.execute(schema)

    def close(self) -> None:
        if self._pool is not None:
            self._pool.close()
            self._pool = None

    def save(self, event: TelemetryEvent) -> bool:
        payload = event.model_dump(mode="json")
        with self.pool.connection() as connection, connection.transaction():
            inserted = connection.execute(
                """
                INSERT INTO telemetry_events (
                    event_id, device_id, sequence, observed_at, latitude, longitude,
                    speed_kph, engine_temp_c, vibration_mms, payload_t, fuel_pct,
                    fault_code, raw_payload
                )
                VALUES (
                    %(event_id)s, %(device_id)s, %(sequence)s, %(observed_at)s,
                    %(latitude)s, %(longitude)s, %(speed_kph)s, %(engine_temp_c)s,
                    %(vibration_mms)s, %(payload_t)s, %(fuel_pct)s, %(fault_code)s,
                    %(raw_payload)s
                )
                ON CONFLICT (event_id) DO NOTHING
                RETURNING event_id
                """,
                {
                    **payload,
                    "event_id": event.event_id,
                    "observed_at": event.observed_at,
                    "raw_payload": Jsonb(payload),
                },
            ).fetchone()
            if inserted is None:
                return False
            connection.execute(
                """
                INSERT INTO device_latest (
                    device_id, event_id, sequence, observed_at, latitude, longitude,
                    speed_kph, engine_temp_c, vibration_mms, payload_t, fuel_pct,
                    fault_code
                )
                VALUES (
                    %(device_id)s, %(event_id)s, %(sequence)s, %(observed_at)s,
                    %(latitude)s, %(longitude)s, %(speed_kph)s, %(engine_temp_c)s,
                    %(vibration_mms)s, %(payload_t)s, %(fuel_pct)s, %(fault_code)s
                )
                ON CONFLICT (device_id) DO UPDATE SET
                    event_id = EXCLUDED.event_id,
                    sequence = EXCLUDED.sequence,
                    observed_at = EXCLUDED.observed_at,
                    latitude = EXCLUDED.latitude,
                    longitude = EXCLUDED.longitude,
                    speed_kph = EXCLUDED.speed_kph,
                    engine_temp_c = EXCLUDED.engine_temp_c,
                    vibration_mms = EXCLUDED.vibration_mms,
                    payload_t = EXCLUDED.payload_t,
                    fuel_pct = EXCLUDED.fuel_pct,
                    fault_code = EXCLUDED.fault_code
                WHERE (EXCLUDED.observed_at, EXCLUDED.sequence)
                    >= (device_latest.observed_at, device_latest.sequence)
                """,
                {
                    **payload,
                    "event_id": event.event_id,
                    "observed_at": event.observed_at,
                },
            )
            return True

    def list_latest(self) -> list[DeviceSnapshot]:
        with self.pool.connection() as connection:
            rows = connection.execute(
                """
                SELECT device_id, sequence, observed_at, latitude, longitude,
                       speed_kph, engine_temp_c, vibration_mms, payload_t,
                       fuel_pct, fault_code
                FROM device_latest
                ORDER BY device_id
                """,
                row_factory=dict_row,
            ).fetchall()
        return [DeviceSnapshot.model_validate(row) for row in rows]

    def history(self, device_id: str, limit: int) -> list[TelemetryEvent]:
        with self.pool.connection() as connection:
            rows = connection.execute(
                """
                SELECT raw_payload
                FROM telemetry_events
                WHERE device_id = %s
                ORDER BY observed_at DESC, sequence DESC
                LIMIT %s
                """,
                (device_id, limit),
                row_factory=dict_row,
            ).fetchall()
        return [TelemetryEvent.model_validate(row["raw_payload"]) for row in rows]

    def event_count(self) -> int:
        with self.pool.connection() as connection:
            row = connection.execute(
                "SELECT count(*) AS count FROM telemetry_events",
                row_factory=dict_row,
            ).fetchone()
        return int(row["count"])
