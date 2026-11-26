# ADR 0004: Human Authorization for Mutations

## Status

Accepted target decision, 2026-11-25. Implementation is planned beyond Phase 0.

## Context

An LLM may misunderstand intent, target identity or contextual consent.

## Decision

Every creation, cancellation and reschedule passes through the Action Controller. Persist immutable mode/session-bound actions; validate explicit consent, identity, integrity and expiry, atomically claim in PostgreSQL and revalidate facts. Conversational approval and UI buttons use the same backend authorization.

## Alternatives considered

Implicit approval and LLM-only consent are unsafe; button-only consent excludes natural-language interaction. Read-only queries remain available without confirmation.

## Consequences

Extra turns add friction. Changing payloads requires new consent; cached slots and model-supplied IDs never authorize execution. Basic protection must exist before Phase 3 exposes any Agent write tool.
