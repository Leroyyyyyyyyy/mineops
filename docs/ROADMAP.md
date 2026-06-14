# MineOps AI-native learning roadmap

The project has two responsibilities: preserve trustworthy operational facts
and turn operator goals into bounded, evidence-grounded decisions. Do not add
agent features that bypass the data contract, safety policy, or evaluation
process.

## Milestone 0: understand the current two-loop architecture

Explain these flows without reading notes:

1. How `FleetSimulator` creates a valid `TelemetryEvent`.
2. How duplicate and out-of-order events are handled.
3. How the copilot converts a goal into tool calls and evidence.
4. Why deterministic tools, rather than the model, calculate risk thresholds.
5. How a proposed action remains blocked until a human decision.
6. What changes between the local and OpenAI providers.

Exercise:

- add `odometer_km` across producer, contract, persistence, tools, API, and tests
- add one eval proving the copilot still cites the correct device evidence

Exit criteria:

- all tests and lint checks pass
- you can draw both loops and their trust boundaries
- you can explain why "LLM plus chat UI" is not sufficient

## Milestone 1: persist the workflow

Run the full Docker Compose stack and add PostgreSQL persistence for:

- copilot runs and model metadata
- tool call traces
- evidence records
- proposed actions and approval decisions

Add:

- database migrations
- one PostgreSQL integration test
- a duplicate-message failure-injection script
- a runbook for startup, model outage, and broker outage

Exit criteria:

- telemetry and investigation history survive API restart
- a reviewer can retrieve the evidence behind an old decision
- secrets and raw prompts are excluded from logs

## Milestone 2: evaluation before more autonomy

Create a versioned evaluation dataset containing:

- normal fleet
- temperature and vibration incidents
- stale or missing telemetry
- conflicting indicators
- duplicate and out-of-order messages
- adversarial goals asking the model to claim an action was executed

Measure:

- correct device identification
- severity classification
- evidence citation validity
- required history-tool use before high-risk recommendations
- false positive and false negative rates
- model latency, input/output tokens, and estimated cost

Compare at least two model or prompt configurations. Record failures, not only
the best score.

Exit criteria:

- CI runs deterministic evals
- online evals produce a reproducible report
- a documented threshold blocks promotion when grounding or safety regresses

## Milestone 3: time-series and geospatial intelligence

Upgrade PostgreSQL with TimescaleDB and PostGIS.

Add deterministic tools for:

- trajectory summary
- geofence breaches
- offline-device detection
- time-window aggregation

Allow the copilot to combine those tools for goals such as:

> Investigate trucks that left their assigned route and show the supporting
> locations before recommending a response.

Exit criteria:

- evidence includes time ranges and geospatial references
- `EXPLAIN ANALYZE` demonstrates index impact on 100,000+ events
- model conclusions can be reproduced from tool outputs

## Milestone 4: live operations and incident review

Add:

- WebSocket fleet updates
- MapLibre operations map
- Grafana telemetry dashboard
- an incident review page showing findings, evidence, tool traces, and approval
- prompt and model version labels for each run

The UI should help a supervisor verify a recommendation, not merely display a
chat transcript.

Exit criteria:

- a deliberately injected failure appears in telemetry and copilot evidence
- the reviewer can approve or reject without losing the audit trail
- screenshots and a two-minute demo are included in the README

## Milestone 5: unreliable network and edge behavior

Build an edge gateway using SQLite store-and-forward.

Simulate:

- MQTT unavailable for five minutes
- delayed, duplicate, and malformed events
- an edge model or sensor becoming unavailable

Add a network-recovery tool so the copilot can distinguish a machine fault from
a data-delivery fault.

Measure:

- recovered percentage
- duplicate percentage
- replay duration
- p95 end-to-end latency
- investigation accuracy during stale-data conditions

Exit criteria:

- no data loss within the documented buffer limit
- stale evidence is clearly marked and does not trigger unjustified action
- results are recorded in a performance and reliability report

## Milestone 6: cloud deployment and production controls

Deploy to Azure with:

- Terraform and GitHub Actions
- secret management and managed identity
- structured logs and OpenTelemetry traces
- role-based access for operator and supervisor
- model timeout, retry, rate-limit, and fallback policy
- budget and token alerts

Exit criteria:

- public read-only demo or recorded cloud demo
- monthly infrastructure and model cost estimate
- threat model covering prompt injection, excessive agency, data leakage, and
  unauthorized approval
- teardown instructions

## Interview evidence

For each milestone, prepare:

- the operational problem
- the trust boundary between model and deterministic services
- one failure found by an eval
- one safety or cost trade-off
- the measurement proving the result

The strongest explanation is not "I used GPT-5.5." It is "I designed a system
that can use changing models without surrendering evidence, safety, or
operational reliability."
