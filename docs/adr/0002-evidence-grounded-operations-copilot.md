# ADR 0002: Evidence-grounded operations copilot

## Status

Accepted for the AI-native MVP.

## Context

Adding a chat box to a telemetry dashboard would not make MineOps AI-native.
The model must participate in the operational workflow while remaining bounded
by deterministic data access, traceable evidence, and human authority.

The project must also run in CI and in a portfolio demo without requiring a
paid API key.

## Decision

- The copilot accepts an operational goal rather than a fixed dashboard query.
- An agent can choose from narrow, read-only tools for fleet risk and device
  history.
- Tool outputs produce evidence IDs. Findings and actions must cite them.
- Model output is validated into Pydantic structured output.
- Isolation, shutdown, dispatch, and maintenance actions are proposals only.
  A separate human decision endpoint records approval or rejection.
- Every run records provider, model, latency, tool calls, evidence, and token
  usage when available.
- The default local provider is deterministic and testable. Setting
  `MINEOPS_COPILOT_PROVIDER=openai` enables GPT-5.5 through the Responses API.

## Consequences

Benefits:

- the AI workflow is part of the product's main operational loop
- evidence and tool traces make recommendations auditable
- deterministic tests catch grounding and action-policy regressions
- the provider boundary supports offline demos and model comparison

Limitations:

- run and approval state is in memory
- thresholds are configuration-by-code rather than site policy
- approval records are not authenticated
- the local provider understands only the implemented investigation pattern
- the OpenAI path requires an API key and a separate online evaluation budget

The next step is persistent run storage, authenticated roles, richer policy
tools, and an evaluation report comparing model quality, latency, and cost.
