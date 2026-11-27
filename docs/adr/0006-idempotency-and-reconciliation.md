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

## Phase 4 implementation evidence

The existing five tables now hold versioned execution-intent, turn lease and
reconciliation-token metadata. Shared row locks fence stale dispatch intent and
conditional terminal updates fence stale results. Creation needs a durable verified
response identity; superficially matching bookings remain UNKNOWN. Cancellation
and linked rescheduling can establish desired state without causal proof. Read-only
reconciliation never retries mutations. Old unfenced claims with no intent remain
uncertain; only the new protocol's fenced non-dispatch can be marked FAILED.
No schema rewrite, background worker or cross-system exactly-once guarantee was
introduced. See [implemented recovery](../architecture/reliability-and-recovery.md).

## Phase 6 plan scope

Sequential logical tasks use server identities and request-scoped preparation keys.
Every mutation has independent explicit approval and the existing execution claim.
Scoped orphan recovery and durable action evidence repair plan progress; no completed
write is replayed and UNKNOWN remains blocked until read-only evidence resolves it.
The existing five tables and frozen migration are reused; no general DAG engine or
cross-system exactly-once promise is introduced.
