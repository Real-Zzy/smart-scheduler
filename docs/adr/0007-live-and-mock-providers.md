# ADR 0007: Live and Mock Providers

## Status

Accepted target decision, 2026-11-25. Implementation is planned beyond Phase 0.

## Context

Development and CI must work without real calendars, credentials or model calls.

## Decision

Use typed scheduling and LLM provider boundaries with server-controlled mode fixed per session. Share deterministic workflows and safety policies. Isolate mock/live sessions, action records, cache keys and fixtures. Mock scheduling never calls external APIs.

## Alternatives considered

Separate mock business workflows drift from production behavior; using live credentials in CI risks accidental writes and nondeterminism.

## Consequences

Provider contract tests are required. Deterministic fixtures cannot validate account permissions or live model behavior, so separately approved live experiments remain necessary. The Phase 0 read-only verifier is a developer diagnostic, not the production provider.
