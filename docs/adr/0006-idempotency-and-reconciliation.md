# ADR 0006: Idempotency and Reconciliation

## Status

Accepted target decision, 2026-11-25. Implementation is planned beyond Phase 0.

## Context

A process may die after sending a mutation but before saving its result.

## Decision

Use immutable action identity, unique scoped idempotency records and PostgreSQL atomic execution claims. Record dispatch evidence, keep uncertain outcomes UNKNOWN and reconcile against Cal.com. Stale EXECUTING records after restart become UNKNOWN, never automatic retry candidates. Redis locks are advisory coordination only.

## Alternatives considered

Blind retries can duplicate bookings; treating a timeout as FAILED hides real effects; distributed exactly-once claims without provider guarantees are unjustified.

## Consequences

Local idempotency cannot guarantee strict exactly-once external execution without corresponding external guarantees. Unresolved outcomes may need manual review; reconciliation must not fabricate proof or trigger automatic compensating mutations.
