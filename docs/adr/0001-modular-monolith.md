# ADR 0001: Modular Monolith

## Status

Accepted target decision, 2026-11-25. Implementation is planned beyond Phase 0.

## Context

The challenge needs clear boundaries within a five-day delivery budget.

## Decision

Use one FastAPI deployment with agent, domain, services, integration, repository, schema and core modules. Separate transport and business logic through typed contracts.

## Alternatives considered

Microservices add deployment and distributed transaction costs; an unstructured single module makes safety review harder.

## Consequences

Shared deployment simplifies local execution but modules share process failures and must enforce boundaries through code review and tests.
