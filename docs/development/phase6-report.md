# Phase 6 Completion Report

**Phase 6 final acceptance: PASS — ACCEPTED.**
Verification date: November 27, 2026. Phases 0–5 remain accepted. Phase 7 is not started.
All results below are local observations unless explicitly identified as historical,
documented or NOT_TESTED. No paid inference or real scheduling mutation was run.

## 1. Executive Summary

PASS: implemented bounded durable multi-intent plans, deterministic daily briefings,
explainable ranking of actual provider slots and primary-attendee/additional-guest
contracts. React, SSE and CLI use the same ConversationService and existing safety
boundaries. Each scheduling mutation requires independent approval. Final automated
coverage totals 313 passing tests: 194 offline, 92 real-service, 18 frontend and nine
browser scenarios. No automatic commit, push or Phase 7 implementation occurred.

## 2. Initial Repository and Environment Status

PASS: initial checkout was clean at 4435e98, the accepted Phase 5 commit. Read AGENTS,
README, architecture, requirements, roadmap, prior reports and relevant ADRs; inspected
actual conversation, persistence, authorization, recovery, provider, browser and CI
contracts before editing. Preserved the accepted baseline of 182 offline, 81 real
infrastructure, 16 frontend and six browser scenarios; the expanded suites retain them.
A bounded Docker responsiveness check succeeded. Dedicated integration services were
available. Used Python 3.13.9 and existing task-local Node 22.22.2 rather than replacing
incompatible system Node 20.3.1. Owner .env was not read or modified.

## 3. Files Created and Modified

| Area | Files |
| --- | --- |
| New typed advanced contracts | backend/app/schemas/advanced.py; expanded schemas/agent.py and scheduling.py |
| New deterministic services | backend/app/services/planning.py; daily_summary.py; slot_ranking.py |
| Shared workflow and safety integration | conversation.py; mutation_execution.py; recovery/actions.py and turns.py |
| Existing providers/configuration | integrations/llm/live.py and mock.py; integrations/cal/contracts.py, live.py and mock.py; core/config.py and resources.py |
| CLI, events and diagnostic | scripts/chat_cli.py; verify_openai.py; backend/app/runtime/streams.py; Makefile |
| React | AdvancedCards.tsx; Cards.tsx; App.tsx; styles.css; types/api.ts |
| Focused tests | backend unit/agent/test_advanced.py; integration/test_advanced.py; frontend/tests/advanced.test.tsx; e2e/advanced.spec.ts; fixtures.ts and prove_records.py |
| Deployment | compose.yml; .env.example; frontend/playwright.config.ts |
| Documentation | README; AGENTS; canonical/Agent/web/advanced architecture; requirements; roadmap; tooling; ADR 0006; Cal.com API reference; this report |

No existing unrelated changes were overwritten. Screenshots and temporary acceptance
helpers remain ignored or outside the repository; no private transcript is committed.

## 4. Dependency and Schema Changes

PASS: no dependencies, root manifest, dependency lockfiles, database models or
migration history changed. Existing Task rows, their single dependency edge and
structured metadata support bounded sequential plans. The owning conversation task
contains active typed plan state; ordered logical children retain task outcomes.
Messages preserve historical plan snapshots. Summary intent maps to the existing
read-only database intent rather than changing an enum or frozen revision 0001.

## 5. Multi-intent Extraction

PASS: finite typed task proposals contain intent, description, parameters and at most
one earlier indexed dependency. The server assigns trusted IDs and confirmation
requirements. Default MAX_PLAN_TASKS is five, configurable from two through ten.
Invalid/forward/self/cyclic dependencies and excessive decomposition request
clarification; requested tasks are not silently discarded. Single-operation behavior
is preserved. Mock supports documented representative English phrases, not general
language accuracy. Updated live structured extraction compatibility is NOT_TESTED.

## 6. Task Plan Architecture

PASS: PlanCoordinator runs inside the existing ConversationService and invokes its
single-intent workflows sequentially. It persists before execution and interruption,
stops for missing information or approval and records actual results. Task states
include pending, executing, waiting_information, waiting_approval, succeeded, failed,
rejected, blocked, unknown and skipped; aggregate states distinguish completed,
partial_failure and unknown. Traversal is finite. No second Agent, workflow platform,
parallel mutation execution, custom checkpointer or long-lived transaction is added.

## 7. Dependency Management

PASS: one earlier prerequisite per task deliberately limits the dependency model.
Cancel-then-book uses the verified original booking snapshot only after successful
cancellation, queries fresh availability and prepares a separate action. Cancellation
does not guarantee bookability. Dependent reads query provider state after verified
writes. Rescheduling propagates the latest verified replacement UID; an integration
test verifies a dependent cancellation targets that replacement after service restart.

## 8. Human Approval Within Plans

PASS: each write has its own immutable action, exact preview, expiration, session,
mode, approval and PostgreSQL claim. Internal task continuation clears inherited
browser approval and uses neutral input. Overall plan acceptance grants no write
permission. Target prefixes cannot turn partial user text into whole-input consent.
Editing the active task supersedes its prior action and requires fresh approval;
later-task clarification does not alter the active task or completed outcomes.
Existing duplicate request/button, candidate identity and stale preview guards remain.

## 9. Partial Failure and Recovery

PASS: successful outcomes remain durable. Rejected/failed prerequisites block
related work and further writes; safe independent reads may continue. No automatic
compensation occurs. UNKNOWN blocks dependent writes and is never retried. Existing
read-only reconciliation can verify the outcome and permit a fresh dependent preview.
Plan-scoped preparation identities prevent action collisions between tasks in one
turn. Scoped orphan recovery finds the existing action after process interruption,
restores exact details and requires fresh approval. Reload/restart and duplicate
approval tests establish no repeated completed mutation. No external exactly-once
guarantee is claimed.

## 10. Daily Schedule Summary

PASS: DailyScheduleSummaryService consumes actual bounded BookingService results
for one selected local day. It reports count, upcoming/in-progress/completed/pending
counts, scheduled/occupied/working minutes, overlap intervals, working gaps, longest
gap, earliest/latest endpoints and upcoming booking details. Default working hours
are 09:00–17:00 local; server configuration is not a persistent user preference.
The agenda Daily briefing control invokes the shared conversation workflow.

## 11. Deterministic Summary Calculations

PASS: all arithmetic is deterministic Python. Accepted, pending and awaiting-host
records conservatively occupy time; cancelled, rejected and superseded originals
are excluded. Scheduled durations sum day-clipped intervals. Occupied duration is
their union; working occupancy clips that union to configured hours. Adjacency is
not an overlap. Unallocated intervals complement known occupancy, never provider
availability. Tests cover overlaps, adjacency, midnight, outside/partial working
hours, pending policy, empty/partial results and 23/25-hour DST days with exact values.
Partial counts/occupied durations are lower bounds; gaps are provisional and absent
known conflicts cannot prove zero conflicts across an incomplete calendar.

## 12. Smart Slot Scoring and Explanations

PASS: rank only actual AvailabilityService candidates after existing hard filters.
Exact available requested times are preserved; chronological ordering is available.
Default heuristic weights are preference 0.40, buffer 0.25, fragmentation 0.20 and
earlier time 0.15. Applicable factors normalize by their weight sum. Preference uses
local start hour; buffer saturates at fifteen minutes from known adjacent bookings;
fragmentation preserves the longest known working gap; earlier score uses the
candidate span. Ties sort chronologically. Partial/unavailable booking evidence omits
buffer/fragmentation and states that limitation. Actual factors generate explanations.
Selection alone does not approve, and dispatch still checks fresh availability.
No learned weights or measured recommendation-effectiveness claim is made.

## 13. Multiple-attendee Capability and Limitations

PASS for implemented and simulated capability: one primary attendee plus up to ten
additional validated, deduplicated guest emails. Primary-address duplicates are
removed; missing/invalid guest data requests clarification. Immutable previews bind
material participant data. Mock preserves guests through rescheduling; live request
serialization and response parsing have HTTP-mocked tests. Missing/conflicting guest
evidence retains uncertainty rather than implying success or permitting a retry.

Documented provider capability: the official
[create booking contract](https://cal.com/docs/api-reference/v2/bookings/create-a-booking)
for API version 2026-02-25 includes guests as an optional email array. Event-specific
restrictions remain provider-enforced; existing unsupported event variants remain
unsupported. Guest calendar availability is not checked. NOT_TESTED: actual live
guest creation/rescheduling. Documented and mocked support is not live verification.

## 14. React and SSE Integration

PASS: Plan Card renders ordered tasks, dependencies, status, results, errors and
aggregate outcomes; it grants no approval. Existing confirmation cards remain the
only browser mutation approval controls. Daily Summary Card displays backend-derived
metrics, an occupancy meter, gaps, overlap warnings, upcoming bookings and limitations.
Actual slot explanations and recommendation labels accompany selectable candidates.
CLI displays plan statuses, summary totals and ranking explanations.

Real events include plan_created, plan_updated, task_started, task_completed,
task_blocked, plan_completed, summary_calculated and slots_ranked. Existing envelopes
and final typed responses carry plan/summary/recommendation data. No progress or
artificial token output is fabricated. Prior stale-stream, agenda invalidation,
workspace security and disconnect tests remain passing.

## 15. Mock and Live Provider Behavior

PASS: both language providers share the downstream planner, services and authorization
policy. Mock scheduling remains synthetic and isolated; it never calls Cal.com.
Live extraction prompts describe finite task, summary, preference and guest fields.
NOT_TESTED: updated live structured extraction and live guest lifecycle. Prior
accepted OpenAI diagnostics and owner-approved Cal.com lifecycle are historical;
they were not repeated and do not prove the new schema. Optional separately invoked
make verify-openai ARGS=--advanced adds three synthetic schema checks after the
existing two diagnostic methods. Only --help was executed here; no paid request ran.

## 16. Backend Automated Test Results

PASS: UV_CACHE_DIR=/private/tmp/calpilot-uv-cache make check exited 0 on the final
repository. Ruff lint/format, strict mypy (62 source files), Markdown and repository
checks passed. Pytest passed 194 offline tests in 4.20 seconds, preserving all 182 and adding twelve
focused advanced cases. An earlier run passed lint/types/tests/docs but exited 2
because one new test needed formatting; that file was formatted and final checks
were rerun successfully. No assertions or accepted tests were removed.

## 17. Real Infrastructure Integration Results

PASS: UV_CACHE_DIR=/private/tmp/calpilot-uv-cache make integration-up exited 0 on
dedicated calpilot-phase1-tests PostgreSQL/Redis, with no owner database access.
UV_CACHE_DIR=/private/tmp/calpilot-uv-cache make test-integration exited 0: 92 tests in 30.54 seconds,
preserving all 81 and adding eleven advanced scenarios. No skips; two unchanged
upstream Redis saver deprecation warnings. Focused advanced runs also passed,
including the final eleven-scenario run in 11.69 seconds.

Coverage includes read plans, replay, independent writes, restart, freed-time
booking, rejection, task-specific clarification, UNKNOWN prerequisite reconciliation,
guest preservation, orphan preparation recovery, whole-input authorization,
replacement UID dependencies and active-preview supersession. All external providers
were mocked/synthetic. Real PostgreSQL transactions and official Redis checkpoints
were exercised; offline success was not substituted for infrastructure proof.

## 18. Frontend Test Results

PASS: PATH=/private/tmp/calpilot-node/node_modules/.bin:$PATH make frontend-check
exited 0. ESLint, Prettier, TypeScript, eighteen Vitest tests across four files and
the production Vite build passed. Preserved all sixteen tests and added plan/UNKNOWN/
blocked presentation and partial daily summary metrics. Output was 2268 transformed
modules, CSS 20.30 kB and JavaScript 358.97 kB before gzip; no performance improvement
claim is inferred. Node 22.22.2 was task-local; no dependency lockfile change occurred.

## 19. Browser E2E Results

PASS: PATH=/private/tmp/calpilot-node/node_modules/.bin:$PATH
PLAYWRIGHT_BASE_URL=http://localhost:13000 npm run test:e2e --prefix frontend exited
0: nine scenarios passed in 1.8 minutes on the final-image four-service deployment.
All six accepted scenarios remain, including full lifecycle, stale/reloaded approval,
mobile layout, progressive SSE/security, delayed-stream isolation and UNKNOWN recovery.

Three added scenarios verify: cancellation then independent freed-time booking with
reload; completed read plus rejected prerequisite and restored blocked dependent;
and exact daily metrics plus actual ranked slots whose selection only prepares a
preview. Guarded read-only audit assertions establish one mutation per approved
action and distinct button identities, no dependent dispatch before approval,
preserved partial outcomes and no booking dispatch from slot selection.

Captured and inspected actual synthetic advanced-plan, daily-summary and
recommendations screenshots; preserved mobile/tablet overflow checks also passed.
These are targeted visual checks, not a comprehensive accessibility audit or visual
rendering of Mermaid diagrams. Screenshot artifacts remain ignored.

## 20. Docker and CI Status

PASS: python /private/tmp/calpilot-phase6-stack.py build and up exited 0 using
synthetic test configuration, --env-file /dev/null and the retained isolated
calpilot-phase5-acceptance project. Initial frontend startup encountered occupied
port 3000; a temporary override used loopback 13000 and matching WEB_ORIGINS, then
up --no-build succeeded. No owner service was stopped. Locked dependency layers
were reused; no duplicate acceptance stack or unnecessary image rebuild was needed.

Final backend image: sha256:ee14a0ec8c4b4f14d15d96d9c01c89e2dd1cf1f92768487a2ce96211a1388edf.
Final frontend image: sha256:1714a300e6cc6143dfcd0389137eca1cc569c71657cd220c28f336411b407cfe.

PASS: python /private/tmp/calpilot-phase6-verify.py exited 0: four healthy services,
only loopback frontend exposed, expected project volumes, 62 packaged source/config
hashes matching checkout, 65 installed runtime versions matching uv.lock, non-root
backend UID, no packaged .env, empty external keys and conversation-wide tracing
guard. Served assets matched the current production build. All four packaged
chat/recovery/lifecycle/OpenAI help commands passed; Nginx live/ready health returned
HTTP 200. No full interactive CLI lifecycle or live diagnostic was rerun in this phase.

PASS: quiet Compose validation for both synthetic deployment and integration files,
uv lock --check --offline (98 packages), unchanged manifests/lockfiles/migrations and
git diff --check. Existing CI discovery includes every new test without workflow
changes. NOT_TESTED: remote GitHub Actions execution and Mermaid visual rendering.
Cleanup stopped only the isolated acceptance/integration projects without -v;
final inspection confirmed no isolated project containers remain and both
persistent acceptance volumes are retained.

## 21. Security and Privacy Verification

PASS: .env remains ignored, untracked and unstaged, checked through Git metadata
without opening it. No actual credentials, owner attendee data or private API response
was printed or committed. Synthetic overrides supplied empty external keys. No live
Cal.com or paid OpenAI request occurred. Plan events expose sanitized IDs/statuses/
counts; Developer Mode does not expose raw prompts, participant emails or provider
bodies. Material details remain in the normal protected previews. Conversation-wide
tracing remains disabled, independently checked in the image. Existing security,
mode/session isolation, claim, lease, UNKNOWN and stale-authority tests remain passing.
Final diff/secret-pattern review found no secret material or unrelated changes.
Nothing was staged, committed or pushed.

## 22. Architecture Deviations

PASS: no approved architecture deviation. Existing single-Agent modular monolith,
LangGraph, PostgreSQL, official Redis saver, provider interfaces and four containers
are preserved. Bounded plans reuse current task metadata/dependency columns rather
than introducing a migration or general DAG system. Six focused Mermaid diagrams
supplement every existing architecture diagram unchanged. The alternate local
acceptance port is an environmental override, not a product deployment change.

## 23. Known Issues and Blockers

No mandatory acceptance blocker remains. NOT_TESTED: updated live model schema,
live guest lifecycle, remote CI, visual Mermaid rendering and comprehensive
accessibility audit. These limits are explicit; no live capability is marked verified
from simulation. Mock parsing remains a finite documented phrase subset. Plans allow
one earlier prerequisite and sequential execution. Bookings are not a full external
calendar mirror; ranking is a heuristic and gaps are not guaranteed bookable.
No automatic compensation, uncertain-write retry, general DAG, saved preferences or
contact memory is implemented. Two upstream saver warnings remain non-blocking.

## 24. Acceptance Criteria Matrix

| Area | Status | Evidence |
| --- | --- | --- |
| Bounded extraction and backward compatibility | PASS | Expanded offline and preserved conversation tests |
| Durable plans, dependencies, clarification | PASS | Real-service restart, update, replay and freed-time tests |
| Independent approval and immutable previews | PASS | Integration and browser audit; supersession and prefix tests |
| Partial failure, UNKNOWN and recovery | PASS | Rejection/blocked browser proof and uncertain/orphan integrations |
| Latest replacement UID in a plan | PASS | Reschedule then dependent cancellation integration |
| Deterministic daily analytics and partial semantics | PASS | Exact arithmetic/DST fixtures and actual browser metrics |
| Real-slot ranking and fresh authorization | PASS | Factor tests and preserved conflict/candidate safety tests |
| React, SSE, CLI shared contracts | PASS | Browser suite, frontend tests, backend tests and packaged help |
| Guest contracts and Mock/HTTP-mocked behavior | PASS | Validation, preview, serialization and reschedule tests |
| Actual live guests and updated live model schema | NOT_TESTED | Explicit optional manual verification; no live calls |
| Backend/frontend quality | PASS | 194 offline, 92 infrastructure, eighteen frontend tests |
| Final-image deployment and browser acceptance | PASS | Nine scenarios, health, source hashes, assets, privacy |
| Remote CI and diagram rendering | NOT_TESTED | No remote run or rendered-diagram claim |
| Phase 6 mandatory local criteria | PASS | ACCEPTED; no mandatory blocker |

## 25. Phase 7 Readiness

PASS: ready for separate Phase 7 authorization. The durable advanced workflows,
deterministic metrics, documented ranking and local automated evidence provide the
foundation for expanded evaluation and CI work. Phase 7 has not started. Full tracing,
formal accuracy benchmarks and cloud/public deployment remain outside this phase.
Optional live contract verification remains separately controlled.

## 26. Recommended Manual Actions

Review the report and diff. Run ordinary Mock deployment with make up when desired;
the acceptance helpers are temporary local artifacts, not production commands.
Use Node 22.22.2 for frontend tooling. Do not point automated browser tests at Live
Mode. If separately authorized, run the synthetic advanced OpenAI diagnostic and
independently approved guest lifecycle; record their results separately. Every real
mutation still requires its own exact preview and approval. Do not pipe approval,
retry UNKNOWN or silently clean up real bookings. No commit, push or Phase 7 work
is automatic.
