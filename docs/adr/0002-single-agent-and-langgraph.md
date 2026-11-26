# ADR 0002: Single Agent and LangGraph

## Status

Accepted target decision, 2026-11-25. Implementation is planned beyond Phase 0.

## Context

Scheduling needs multi-turn language understanding and predictable execution.

## Decision

Use one Agent, LangGraph checkpoints, structured output and finite tool contracts. Python owns deterministic validation, calculations and workflow transitions. The LLM cannot construct arbitrary HTTP requests or authorize mutations.

## Alternatives considered

A free-running tool loop is less predictable; multiple agents violate scope and add coordination complexity; a fully rules-only parser limits language understanding.

## Consequences

Graph state and model contracts require tests and version management. Deterministic mock LLM behavior supports offline reproducibility but cannot establish live model quality.
