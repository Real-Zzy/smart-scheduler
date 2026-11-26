# Development Roadmap

All future phases are **NOT STARTED**. Phase 0 repository work and blocked live
verification are tracked separately in [the report](phase0-report.md). These phases
are engineering gates within a five-day challenge, not nine separate delivery days.

| Phase | Objective and dependencies | Deliverables | Acceptance gate |
| --- | --- | --- | --- |
| 0: Repository Initialization and API Verification | Inspect repository and verify current official APIs | Architecture, requirements, ADRs, read-only verifier, tests, tooling and CI | Repository checks pass; mandatory account reads verified or explicitly blocked; no full acceptance while blocked |
| 1: Backend and Data Foundation | Depends on Phase 0 design and documented blockers | FastAPI skeleton, settings, typed contracts, Alembic application records, PostgreSQL/Redis, Compose and health checks | Local containers healthy, schema reproducible, mock mode default, session isolation and secret boundaries tested; resolve saver/image compatibility |
| 2: Cal.com Integration and Mock Providers | Depends on Phase 1 contracts and API documentation | Shared async CalClient, isolated mock scheduler, endpoint contracts and provider errors | Actual IDs, pagination, timezones, timeouts and permissions handled; mock tests offline; separately gated live checks |
| 3: Core Agent Workflows | Depends on Phase 2 services and basic authorization foundation | Single LangGraph Agent, structured extraction, clarification, contextual references and four core workflows | Before enabling ANY Agent write: durable immutable actions, explicit confirmation, ownership/integrity/expiry checks, atomic claim, revalidation and safe UNKNOWN handling pass tests |
| 4: Safety and Reliability | Strengthens Phase 3 protection | Expanded idempotency, recovery/reconciliation, concurrency and interrupted-execution handling | Replays cannot duplicate dispatch; stale claims reconcile; uncertain mutations are never blindly retried; adversarial authorization tests pass |
| 5: React Workspace and SSE | Depends on API/event contracts and protected actions | React workspace, Nginx build, REST/SSE proxy, cards, confirmation and reconnect behavior | Four P0 flows work through English UI; disconnect preserves durable outcomes; only localhost frontend published |
| 6: Advanced Agent Features | Only after all P0 capabilities pass; depends on Phase 5 | Selected P1 multi-intent, summaries, recommendations and developer tooling | Independent confirmations, dependency handling and partial success tested; additions cannot weaken P0 safety |
| 7: Testing, Evaluation, and CI | Expands checks already required in every phase | Integration, Playwright, Agent dataset, frontend gates and build checks | Mock full-stack suite passes without credentials; measured evaluation results recorded; observed remote CI distinguished from local results |
| 8: Documentation and Final Delivery | Depends on P0 acceptance and final regression checks | Setup/run guide, demo video, final repository review and optionally authorized publication | Clean reproducible startup, honest feature/status list, sanitized demonstration, user-approved publication |

Phases 3 and 4 deliberately overlap in safety concerns: mutation protection is a
prerequisite for the first Agent-triggered write, never a later retrofit. Read-only
Agent work may proceed while write authorization is being completed; write tools
remain unavailable until the safety gate passes. Tests accompany each phase rather
than waiting for Phase 7. P1/P2 business functionality is excluded from Phase 0.
