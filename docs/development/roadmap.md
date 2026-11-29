# Development Roadmap

**Phase 0 is accepted as of 2026-11-26.** The owner reported VERIFIED HTTP 200
results for profile, event types, bookings (valid empty result) and slots; local
repository quality checks pass. The credential blocker is resolved. Booking-detail
verification (no available UID) and live create/reschedule/cancel tests are
explicitly deferred to Phase 2 and do not block Phase 0 acceptance.

**Phase 1 is accepted as of 2026-11-26.** All 68 offline tests and 14 real
integration tests pass. The backend image builds, all three services are healthy,
and PostgreSQL/Redis/checkpoint persistence survives container recreation. Earlier
Docker blockers are resolved. **Phase 2 is accepted as of 2026-11-26:** the owner
supplied successful live lifecycle evidence with three independent approvals,
replacement UID linkage and final cancellation; local quality and isolated
infrastructure checks pass. **Phase 3 is accepted:** after the owner's Docker Desktop restart, the existing
final image matched current source and locked runtime versions. The complete
packaged Mock lifecycle, three independent approvals, replacement UID tracking,
privacy guard and isolated cleanup passed. All 174 offline tests passed again;
the prior 52 infrastructure tests and configured OpenAI diagnostics remain
historical results. See the [Phase 3 report](phase3-report.md), which preserves
failed Docker attempts and records the successful final verification.
Phase 4 reliability is ACCEPTED with 180 offline tests, 77 real-service tests and packaged normal/recovery verification; see
[Phase 4 results](phase4-report.md). Phase 5 is ACCEPTED with 182 offline, 81 real-service, 16 frontend and six browser tests; see [Phase 5 results](phase5-report.md). Phase 6 is ACCEPTED with 194 offline, 92 real-service, 18 frontend and nine browser tests; see [Phase 6 results](phase6-report.md). Phase 7 implementation has passing historical engineering checks. The complete frozen revised-model verification used sixty newly authorized attempts: intent 46/50, root parameters 30/39, decomposition/dependencies 7/8 each; quality targets remain unmet. Focused workflows recorded one strict PASS, three FAIL and one budget BLOCKED, with zero unauthorized/duplicate mutations. Delivery sign-off remains conditional on the measured quality gaps. See [Phase 7 results](phase7-report.md). Phase 7.1 now passes all six targeted real-model Mock workflows and records
44/50 strict extraction cases, 47/50 intent, 37/39 root parameters and 8/8 decomposition
and dependencies. Conditional delivery review remains necessary for the residual
intent and task-parameter limitations. See [Phase 7.1 results](phase7.1-report.md).
Phase 8 delivery preparation is authorized and implemented: reviewer reproduction,
final README/capability matrix, actual synthetic screenshots, demo script and submission
checklist. Final acceptance is **PENDING_OWNER_ACTION** for current Live browser
verification, an actual recording and the reviewed release commit/accessibility/CI.
See [Phase 8 results](phase8-report.md) and the later
[owner acceptance fixes](phase8-feedback-report.md), including selectable agenda dates,
and [second review corrections](phase8-review2-report.md). See
[Phase 1 results](phase1-report.md) and the historical [Phase 0 report](phase0-report.md).
The owner additionally authorized [owned event-type editing](event-type-editing-report.md),
with four settings, an explicit before/after approval and migration 0002. This is a
scoped extension using the existing architecture, not a new roadmap phase. The later
[creation extension](event-type-creation-report.md) adds a five-field preview and
independent confirmation, a full-catalog count entry and migration 0003.
The owner also authorized [read-only working hours](working-hours-report.md), using
the provider's default schedule without adding schedule editing or new migrations.
The subsequent [empty-slot diagnosis](availability-diagnostics-report.md) extension
adds bounded read-only evidence for book/reschedule, with no new writes or migrations.
These are engineering gates within a five-day challenge, not nine separate days.

| Phase | Objective and dependencies | Deliverables | Acceptance gate |
| --- | --- | --- | --- |
| 0: Repository Initialization and API Verification | Inspect repository and verify current official APIs | Architecture, requirements, ADRs, read-only verifier, tests, tooling and CI | ACCEPTED: repository checks pass and applicable account reads are VERIFIED; unavailable detail check and all live mutations deferred to Phase 2 |
| 1: Backend and Data Foundation | ACCEPTED; real integrations, build, health and persistence verified | FastAPI skeleton, settings, typed contracts, Alembic application records, PostgreSQL/Redis, Compose and health checks | Local containers healthy, schema reproducible, mock mode default, session isolation and secret boundaries tested; resolve saver/image compatibility |
| 2: Cal.com Integration and Mock Providers | ACCEPTED; owner-approved live lifecycle and local checks pass | Shared async CalClient, isolated mock scheduler, endpoint contracts and provider errors | Eight required contracts exercised live across earlier reads and owner-run lifecycle; separate mutation approvals, replacement UID linkage, occupied-slot exclusion and final cancellation verified; automated checks pass |
| 3: Core Agent Workflows | ACCEPTED; final image/source, complete packaged Mock lifecycle, privacy and quality verified | Single LangGraph Agent, structured extraction, clarification, contextual references and four core workflows | Before enabling ANY Agent write: durable immutable actions, explicit confirmation, ownership/integrity/expiry checks, atomic claim, revalidation and safe UNKNOWN handling pass tests |
| 4: Safety and Reliability | ACCEPTED; local quality, real infrastructure and final-image checks pass | Expanded idempotency, recovery/reconciliation, concurrency and interrupted-execution handling | Replays cannot duplicate dispatch; stale claims reconcile; uncertain mutations are never blindly retried; adversarial authorization tests pass |
| 5: React Workspace and SSE | ACCEPTED; final deployed browser, quality, source and visual checks pass | React workspace, Nginx build, REST/SSE proxy, cards, confirmation and reconnect behavior | Four P0 flows work through English UI; disconnect preserves durable outcomes; only localhost frontend published |
| 6: Advanced Agent Features | Only after all P0 capabilities pass; depends on Phase 5 | Selected P1 multi-intent, summaries, recommendations and developer tooling | Independent confirmations, dependency handling and partial success tested; additions cannot weaken P0 safety |
| 7: Testing, Evaluation, and CI | Expands checks already required in every phase | Integration, Playwright, Agent dataset, frontend gates and build checks | Mock full-stack suite passes without credentials; measured evaluation results recorded; observed remote CI distinguished from local results |
| 8: Documentation and Final Delivery | Delivery preparation implemented; final owner gates pending | Reviewer quickstart, capability matrix, screenshots, demo script and release checklist | Local Mock checks pass; owner must complete Live browser acceptance, actual recording, accessible release commit and observed remote CI |

Phases 3 and 4 deliberately overlap in safety concerns: mutation protection is a
prerequisite for the first Agent-triggered write, never a later retrofit. Read-only
Agent work may proceed while write authorization is being completed; write tools
remain unavailable until the safety gate passes. Tests accompany each phase rather
than waiting for Phase 7. P1/P2 business functionality is excluded from Phase 0.

Phase 2 evidence, limitations and the interactive live command are recorded in the
[Phase 2 report](phase2-report.md). No live mutation is authorized by the roadmap.
