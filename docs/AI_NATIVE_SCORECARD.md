# MineOps AI-native scorecard

Assessment date: 2026-06-12

## Before this update

MineOps was a good industrial IoT and data engineering MVP, but it was not
AI-native. The core workflow succeeded without any model decision, and the
roadmap treated AI as a later anomaly-detection or RAG feature.

## Current status

| Capability | Status | Evidence |
| --- | --- | --- |
| Goal-based interface | Implemented | investigation request accepts an operational goal |
| Tool use | Implemented | fleet risk and device history tools |
| Grounding | Implemented | findings and actions cite evidence IDs |
| Structured output | Implemented | Pydantic report and action contracts |
| Human approval | Implemented | separate approve/reject endpoint |
| Provider boundary | Implemented | deterministic and OpenAI agents |
| Offline fallback | Implemented | deterministic provider is the default |
| Behavioral evals | Initial | critical, warning, and normal regression scenarios |
| Traceability | Initial | provider, model, latency, tool calls, evidence, token usage |
| Persistent audit log | Missing | runs are stored only in API memory |
| Authentication and roles | Missing | reviewer identity is not verified |
| Online model comparison | Missing | requires API credentials and a larger eval set |
| Policy configuration | Missing | safety thresholds are currently code constants |
| Production observability | Missing | OpenTelemetry and dashboards are future work |

## Guardrails

- Models receive narrow read-only tools.
- Deterministic services own telemetry access and threshold calculations.
- The model cannot claim an action has been executed.
- Consequential actions require a separate human decision.
- Tests run without external model availability.
- Future autonomy must be earned through eval results and role-based controls.

## Portfolio claim today

Accurate:

> Built an evidence-grounded mining operations copilot that investigates live
> telemetry through typed tools, returns structured findings with citations, and
> routes high-risk recommendations through a human approval workflow.

Not yet accurate:

> Built a production autonomous mining agent.

The latter requires persistent audit storage, authentication, production
observability, a larger online eval suite, and validated site policies.
