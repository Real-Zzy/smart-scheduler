# ADR 0008: Local Deployment and CI

## Status

Accepted target decision, 2026-11-25. Implementation is planned beyond Phase 0.

## Context

The single-user challenge needs reproducible local setup without cloud infrastructure.

## Decision

Plan four Compose services: Nginx frontend, backend, PostgreSQL and compatible Redis; private network, health-based startup, named volumes, Redis persistence, reproducible installs and multi-stage builds. Publish only localhost frontend. Phase 0 CI runs locked Python, lint, types, offline tests and repository docs/security checks. Expand builds and integration jobs only when implemented.

## Alternatives considered

Cloud deployment and Kubernetes increase scope; host-exposed database/backend ports weaken the local boundary; configuring nonexistent frontend builds creates misleading CI.

## Consequences

Localhost is a security boundary because no login exists. Plan origin/CSRF/session protection before endpoints. CI cannot prove live API behavior and must never receive provider credentials or perform scheduling mutations. Network egress for external HTTPS is needed even with private service networking.
