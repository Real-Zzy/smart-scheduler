# ADR 0005: REST and SSE Streaming

## Status

Accepted target decision, 2026-11-25. Implementation is planned beyond Phase 0.

## Context

The workspace needs incremental text and structured scheduling updates.

## Decision

Use REST for messages and confirmations, SSE for versioned JSON status, text_delta, data, confirmation_required, error and done events. Nginx disables proxy buffering; persist operation outcomes independently of stream lifetime.

## Alternatives considered

WebSockets add bidirectional lifecycle complexity; polling increases latency and repeated requests. SSE supports the required one-way stream with ordinary HTTP.

## Consequences

Reconnect, bounded event replay and Last-Event-ID need explicit design. Disconnect never undoes an external mutation or causes redispatch. SSE is not an operation transaction log.
