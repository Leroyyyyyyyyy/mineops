# ADR 0001: Idempotent event ingestion

## Status

Accepted for the MVP.

## Context

MQTT QoS 1 provides at-least-once delivery. A telemetry event can therefore be
delivered more than once. Remote mine networks can also delay messages, causing
an older event to arrive after a newer event.

If the platform treats every delivery as a new observation, history is
duplicated. If it blindly overwrites the latest-device table, an older message
can make the operations view move backwards.

## Decision

- Every producer creates an immutable `event_id`.
- `telemetry_events.event_id` is the primary key.
- Duplicate inserts use `ON CONFLICT DO NOTHING`.
- All unique events remain in history, including delayed events.
- `device_latest` is updated only when the incoming `(observed_at, sequence)` is
  greater than or equal to the stored value.

## Consequences

Benefits:

- duplicate delivery is safe
- delayed history is retained
- latest state does not regress

Limitations:

- producer clock quality affects ordering
- sequence numbers must be persisted by a real edge device
- the MVP does not yet detect a device reboot that resets its sequence

The reboot case should be addressed later with a boot/session identifier.
