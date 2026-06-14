CREATE TABLE IF NOT EXISTS telemetry_events (
    event_id UUID PRIMARY KEY,
    device_id TEXT NOT NULL,
    sequence BIGINT NOT NULL CHECK (sequence >= 0),
    observed_at TIMESTAMPTZ NOT NULL,
    ingested_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    latitude DOUBLE PRECISION NOT NULL,
    longitude DOUBLE PRECISION NOT NULL,
    speed_kph DOUBLE PRECISION NOT NULL,
    engine_temp_c DOUBLE PRECISION NOT NULL,
    vibration_mms DOUBLE PRECISION NOT NULL,
    payload_t DOUBLE PRECISION NOT NULL,
    fuel_pct DOUBLE PRECISION NOT NULL,
    fault_code TEXT,
    raw_payload JSONB NOT NULL
);

CREATE INDEX IF NOT EXISTS telemetry_events_device_time_idx
    ON telemetry_events (device_id, observed_at DESC);

CREATE TABLE IF NOT EXISTS device_latest (
    device_id TEXT PRIMARY KEY,
    event_id UUID NOT NULL REFERENCES telemetry_events(event_id),
    sequence BIGINT NOT NULL,
    observed_at TIMESTAMPTZ NOT NULL,
    latitude DOUBLE PRECISION NOT NULL,
    longitude DOUBLE PRECISION NOT NULL,
    speed_kph DOUBLE PRECISION NOT NULL,
    engine_temp_c DOUBLE PRECISION NOT NULL,
    vibration_mms DOUBLE PRECISION NOT NULL,
    payload_t DOUBLE PRECISION NOT NULL,
    fuel_pct DOUBLE PRECISION NOT NULL,
    fault_code TEXT
);
