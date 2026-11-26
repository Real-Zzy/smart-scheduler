# ADR 0003: PostgreSQL and Redis Data Ownership

## Status

Accepted target decision, 2026-11-25. Implementation is planned beyond Phase 0.

## Context

Durable consent and operation claims have different needs from runtime context.

## Decision

PostgreSQL owns conversations, messages, tasks, immutable actions, confirmation evidence, execution attempts, audit and idempotency. Redis owns checkpoints, context, caches and expiring locks. Cal.com alone owns scheduling truth. Use Alembic for application schema changes.

## Alternatives considered

Redis-only storage risks losing authorization records; PostgreSQL-only checkpoints depart from the frozen stack and increase runtime load; a local booking database creates competing truth.

## Consequences

Two stores increase operational work. Recover authorization from PostgreSQL, refresh scheduling data from Cal.com, and verify AsyncRedisSaver with the selected Redis image and Search/JSON requirements before pinning.
