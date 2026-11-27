# Phase 4 Completion Report

**Phase 4 final acceptance: PASS — ACCEPTED.** Phases 0–3 remain accepted.
The checks below were independently executed during Phase 4 against local code,
isolated PostgreSQL/Redis and the final backend image. Historical live Cal.com and
OpenAI evidence was not repeated. Phase 5 is ready for separate authorization;
implementation has not started.

## 1. Executive Summary

PASS: added focused, on-demand action reconciliation, interrupted-turn recovery,
checkpoint restoration, durable worker fencing and shared explicit confirmation.
Recovery uses the existing single Agent, scheduling services, action state machine
and five application tables. Insufficient external evidence preserves UNKNOWN;
reconciliation never dispatches a scheduling mutation. No cross-system exactly-once
guarantee is claimed.

## 2. Initial Repository and Environment Status

PASS: the initial checkout was clean at
6e7bcc5 (feat(agent): implement core conversational scheduling workflows).
Inspected AGENTS, README, architecture, Agent implementation, requirements,
roadmap, previous reports, ADRs, actual conversation/authorization/repository/provider
contracts, checkpointer, privacy guard, Docker and CI configuration before editing.

Baseline command UV_CACHE_DIR=/private/tmp/calpilot-uv-cache make check exited 0:
174 offline tests passed in 5.47 seconds, strict mypy checked 47 source files and
formatting checked 64 files. Bounded Docker version inspection succeeded with
Engine 29.7.2. Existing disposable integration services and the retained isolated
acceptance project were reused. No owner database or Redis data was used.

## 3. Files Created and Modified

| Area | Files |
| --- | --- |
| New recovery contracts | backend/app/schemas/recovery.py |
| New recovery services | backend/app/services/recovery/actions.py; turns.py |
| New confirmation and fencing | backend/app/services/confirmation.py; backend/app/runtime/fencing.py |
| Existing service integration | backend/app/services/conversation.py; mutation_execution.py |
| Runtime and responses | backend/app/core/config.py; logging.py; resources.py; backend/app/schemas/agent.py |
| Operator and CLI | scripts/recover_action.py; scripts/chat_cli.py; Makefile |
| Packaging and sample configuration | backend/Dockerfile; compose.yml; .env.example |
| Focused tests | backend/tests/integration/test_recovery.py; backend/tests/unit/recovery/ |
| Architecture | docs/architecture/reliability-and-recovery.md; system-architecture.md; agent-implementation.md; ADR 0006 |
| Status and instructions | README.md; AGENTS.md; requirements.md; roadmap.md; tooling.md; this report |

No application HTTP route, frontend, SSE endpoint or autonomous recovery worker was
added. Actual .env was not modified.

## 4. Dependency and Schema Changes

PASS: no dependency, lockfile, model/table or migration change was needed.
Existing Message.details, Action.result and OperationAttempt.details hold scoped
protocol metadata, leases, staged responses and evidence. Migration 0001 remains
unchanged. Existing database constraints and transitions remain authoritative.

UV_CACHE_DIR=/private/tmp/calpilot-uv-cache uv lock --check --offline exited 0,
resolving the existing 98 packages. git diff --exit-code -- backend/migrations
pyproject.toml uv.lock exited 0. The final image's 65 runtime package versions
matched the lock. Real migration checks remained included in the integration suite.

## 5. Reliability Architecture

PASS: ActionRecoveryService inspects/reconciles one owned action;
TurnRecoveryService restores or retires one stale processing turn;
ConfirmationService binds trusted explicit events to the current durable preview.
TurnLease guards publication, preparation and approval against a retired worker.
The existing ConversationService and Resources.conversation() serve every client.

Claims and fencing are committed before provider reads or writes. No transaction
spans inference, provider IO or user input. Recovery is bounded and on demand;
there is no second Agent, state machine, checkpointer or external scheduler mirror.
See [reliability architecture](../architecture/reliability-and-recovery.md) for
protocol boundaries and six new Mermaid diagrams. The original sixteen canonical
and six Agent diagrams are preserved.

## 6. Booking Creation Reconciliation

PASS: an exact plausible booking is only a candidate. Empty, incomplete or matching
lists without stronger identity evidence leave UNKNOWN. Reads are bounded to three
pages and at most five candidate UIDs. A durable, validated successful mutation
response UID followed by a fresh identity-matching provider retrieval can establish
success with causal proof. The receipt survives a later outcome-persistence failure.

No provider idempotency key or unverified metadata correlation is assumed. Without
such a receipt, even one exact candidate requires manual review. Raw provider
responses and private attendee details are not logged by the diagnostic.

## 7. Cancellation Reconciliation

PASS: reads the exact approved UID and validates its material identity. A verified
cancelled target establishes the desired state; it does not establish that this
particular request caused cancellation. Active or missing targets remain UNKNOWN.
Reconciliation never sends another cancellation request.

## 8. Rescheduling Reconciliation

PASS: supports a verified same-UID target or the provider's linked replacement UID.
The original replacement link and replacement previous-UID relationship must agree,
with matching approved target, duration, event type, attendees and active status.
An unrelated same-time booking is rejected as evidence. Desired-state success and
causal proof are separate. Verified results repair the conversation's latest UID;
subsequent cancellation resolves the replacement, not the superseded UID.

## 9. Stale Action Recovery

PASS: RECOVERY_STALE_SECONDS defaults to 900, configurable from 600 to 86400.
Time alone never proves that a worker stopped. New protocol claims with no durable
dispatch intent can be fenced as known-unsent FAILED. Claims with possible dispatch,
or legacy claims without this proof, become UNKNOWN rather than being replayed.
A worker must still own EXECUTING when recording dispatch intent under a row lock.

Reconciliation has a committed unique token and increasing read-attempt records.
Stale reconciliation can be reclaimed; the old token cannot publish over the new
owner or terminal result. A worker already past durable dispatch intent may still
finish its original remote request; recovery cannot revoke an external request.
It never authorizes a second dispatch.

## 10. Interrupted Turn Recovery

PASS: a stale fenced processing message can recover its staged read response,
existing pending preview, authoritative terminal result or UNKNOWN outcome.
An orphan preparation is found through the scoped request idempotency key.
The old lease is retired before atomic recovered-response publication. A late
worker cannot create another action or overwrite the recovered response.

Interrupted CONFIRMED work is superseded and needs a new preview/approval.
Inference interrupted before durable response staging is not replayed; the user is
asked to restate the request. Legacy processing messages without fencing metadata
remain manual-review cases rather than being force-unlocked.

## 11. Checkpoint Recovery

PASS: missing or inconsistent pending checkpoints are reconstructed from the exact
PostgreSQL action and task context into a new official LangGraph interrupt thread.
The incoming confirmation that discovers the loss cannot execute the action;
a fresh explicit approval follows the restored preview. Expired, superseded,
terminal and uncertain actions cannot be resurrected by a checkpoint.

Lost candidate selection refreshes actual candidates and never applies an old
ordinal to a new list. The suite deletes a real Redis checkpoint and verifies
restoration without duplicate preparation or dispatch. Session/mode scoping remains
mandatory; Redis content cannot independently grant authorization.

## 12. End-to-End Idempotency

PASS: durable request identity preserves completed response replay, rejects a reused
identity with different content and detects an in-progress duplicate. Scoped
preparation locks ensure concurrent identical requests create one action and one
child task. Execution still uses the existing atomic PostgreSQL claim and one
mutation attempt; recovery read attempts are separate ledger entries.

Local deduplication does not imply exactly-once external execution. UNKNOWN is not
a retry permission. An uncertain action blocks new writes while reads and explicit
reconciliation remain available.

## 13. Confirmation Safety

PASS: whole actual user input or a trusted future button event must bind to exact
session, mode, pending action, immutable payload hash and expiration. Text and
button approval share ConfirmationService and the existing durable authorization
mechanism. Quoted/model-derived consent cannot approve. The task's current pending
identity, integrity and sole pending action are revalidated under locks.

Stale browser-style events and racing approvals are tested: only one can win.
There is no public button endpoint yet; a future transport must authenticate and
resolve the server session and exact displayed preview before constructing a
trusted event. A client boolean is not an authorization interface.

## 14. Conflict and Error Recovery

PASS: existing fresh scheduling validation remains in place. Known pre-dispatch
conflicts retain their actual failure state, clear stale previews/candidates and
require a new approval for any changed payload. Lost/expired selections refresh
without silently selecting an alternative. Provider read failures expose retryable
read guidance; uncertain writes remain UNKNOWN. No automatic alternative booking
or retry of an uncertain mutation was introduced.

## 15. Structured Observability and Privacy

PASS: sanitized events cover deduplication, rejected duplicates, stale turns and
claims, checkpoint/pending restoration, reconciliation ownership/outcomes and
conflicts. Existing correlation identities are used; observed finite nonnegative
durations and attempt counts can be logged. Reconciliation evidence is persisted
separately from sanitized operational logs.

Logging excludes credentials, raw prompts/responses, hidden reasoning and attendee
emails. The conversation-wide tracing guard remains active and was verified in the
final image. No LangSmith tracing integration was added. Structured RecoveryInfo
carries safe next steps, read retryability, causal proof and fresh-confirmation
requirements for the CLI and future transports.

## 16. Fault Injection Scenarios

PASS: controlled tests cover claim/preparation failures, a fenced claim before
intent, provider application with a lost response, a successful response followed
by local outcome-persistence failure, persisted result before assistant publication,
real Redis checkpoint loss, concurrent approval and concurrent reconciliation.
Tests assert durable states, attempt metadata and actual simulated dispatch counts.

Late executors cannot overwrite a recovered result or redispatch. Legacy claims,
partial lists, unrelated replacements and unavailable provider reads remain
conservative. These tests simulate specific boundaries; they do not prove every
possible Cal.com outage or external failure mode.

## 17. Automated Test Results

PASS: final UV_CACHE_DIR=/private/tmp/calpilot-uv-cache make check exited 0.
180 offline tests passed in 5.59 seconds and preserve all 174 baseline tests and add six focused contract,
configuration and privacy cases. Ruff, formatting, strict mypy, Markdown and
repository checks pass. Strict mypy checks 53 application source files; formatting
checks 72 Python files. The report's final check result refers to the completed
documentation tree, not only an earlier implementation run.

## 18. Real PostgreSQL and Redis Integration Results

PASS: UV_CACHE_DIR=/private/tmp/calpilot-uv-cache make integration-up exited 0.
UV_CACHE_DIR=/private/tmp/calpilot-uv-cache make test-integration exited 0:
**77 passed in 23.53 seconds**, no skips. This preserves all 52 original tests and
adds 25 recovery/concurrency tests using dedicated disposable services.

The suite exercises actual PostgreSQL locks/claims/transactions, Redis checkpoint
loss, restart recovery, immutable approval, fences, read evidence and replacement
UID context. The final rerun explicitly exercised unavailable, timeout, authentication, rate-limit
and malformed-response reconciliation failures without adding mutation attempts.
Two existing upstream AsyncRedisSaver deprecation warnings remain;
there were no failures. make integration-down removed only its isolated services
and network. No SQLite substitute, owner database or real external API was used.

## 19. Packaged Mock Recovery Verification

PASS: built one final Phase 4 backend image, then reused it without rebuilding:
sha256:b6626384ed9d14aa58a0c4881394e4a5b0188430777518dc903c98d264964b70.
The final image matched all 53 packaged source/configuration hashes and all 65
locked runtime versions. It runs as non-root UID 10001, contains no .env and uses
empty external API keys in the isolated acceptance environment.

python3 /private/tmp/calpilot-phase4-final-verify.py exited 0. The packaged CLI
completed clarification, real Mock slot selection, booking, listing, rescheduling,
replacement UID tracking and cancellation across three processes. Quoted approval
left zero attempts. Exactly three independent approvals/actions produced exactly
one mutation attempt each, and the replacement booking ended cancelled.

python3 /private/tmp/calpilot-phase4-recovery-smoke.py exited 0. Test-process-only
Mock failure injection applied a booking once then lost its response. A fresh
Resources/ConversationService instance preserved durable UNKNOWN. Read-only
reconciliation found an uncorrelated candidate and correctly stayed inconclusive;
exactly one mutation was dispatched. A new write was blocked and grounded listing
remained usable. The packaged recover_action.py --reconcile diagnostic also returned
UNKNOWN/inconclusive with one candidate. No production fault-injection feature was
added. The temporary local harnesses are acceptance tools, not committed interfaces.

## 20. Docker and CI Status

PASS: make build exited 0 using the locked dependency layers.
POSTGRES_PASSWORD=isolated-ci-only docker compose --env-file /dev/null config --quiet
exited 0, without reading .env. Bounded Engine,
Compose and image checks succeeded. The existing calpilot-phase3-acceptance project
and its retained synthetic volumes were reused for Phase 4; all three services
were healthy, readiness/liveness returned HTTP 200, mounts/labels were isolated and
the existing tracing privacy guard passed.

python3 /private/tmp/calpilot-phase4-stack.py down exited 0 and removed only this
isolated project without -v. Persistent acceptance volumes are retained. The disposable
integration project is also stopped. The final cleanup inspection verified no
running containers remain for either test project.

PASS: three existing credential-independent CI jobs are preserved; new tests use
existing discovery. NOT_TESTED: remote CI execution. Local checks and image tests
are not presented as remote CI evidence. NOT_TESTED: visual Mermaid rendering;
no local mmdc renderer was available. Diagram source and inventory were reviewed.

## 21. Architecture Deviations

PASS: no approved architecture deviation. Suggested recovery responsibilities were
implemented as focused existing-service extensions with project-native names.
Structured metadata avoided an unnecessary schema migration. No added dependency,
service, queue, checkpointer, booking mirror or second authorization state machine.

## 22. Known Issues and Blockers

Final Git diff review and git diff --check passed: changes are limited to Phase 4,
with no credential material, unrelated changes or frozen-history edits found.
git check-ignore .env confirmed the ignore rule; git ls-files --error-unmatch .env
returned 1 (untracked), and the staged .env path list was empty. No commit or push
was made.

No mandatory Phase 4 acceptance blocker remains. Safe limitations are intentional:
uncorrelated creation, incomplete/missing provider evidence and legacy unfenced
turns require review; no automatic replay or force-unlock is provided. Definitive
failure from provider absence is not supported; verified failure is limited to
fenced known-unsent work. An external operation already in flight may finish later.

Two upstream deprecation warnings are non-blocking. Visual diagram rendering and
remote CI were not executed. Prior live API/model verification is historical.
Timezone slot presentation and explicit rescheduling success presentation remain
minor future improvements from Phase 2, without expanding this phase.

## 23. Acceptance Criteria Matrix

| Criterion | Status | Evidence |
| --- | --- | --- |
| Conservative read-only action reconciliation | PASS | Exact identity, receipt, linked replacement, missing/partial evidence tests |
| No uncertain mutation replay | PASS | One-dispatch fault tests and packaged UNKNOWN scenario |
| Stale action and turn fencing | PASS | Real PostgreSQL races, late workers and durable response restoration |
| Missing checkpoint safety | PASS | Actual Redis deletion; fresh approval after preview restoration |
| Idempotency and explicit consent | PASS | Duplicate requests/preparation, stale button, concurrent approvals |
| Replacement UID and mode/session isolation | PASS | Full Mock lifecycle, reconciliation context and scoped tests |
| Privacy and structured responses | PASS | Offline logging tests and final-image guard |
| Existing and added offline checks | PASS | 180 tests; lint, format, mypy, Markdown and repository checks |
| Existing and added real infrastructure checks | PASS | 77 tests, no skips |
| Locked image and packaged acceptance | PASS | One image build; 53 hashes; 65 versions; normal and recovery flows |
| Frozen history, secrets and owner data | PASS | No manifest/migration changes; ignored untracked unstaged .env; isolated cleanup |
| Local CI configuration | PASS | Existing three jobs and external-call-independent discovery preserved |
| Remote CI and diagram visual rendering | NOT_TESTED | Not represented as completed local acceptance checks |
| Phase 4 overall | PASS | ACCEPTED; no mandatory check remains blocked |

## 24. Phase 5 Readiness

PASS: ready for a separately authorized Phase 5. Shared typed responses,
RecoveryInfo, explicit trusted confirmation and latest-UID context are available
for future HTTP/React/SSE adapters. Those adapters must authenticate server session
identity, bind exact previews, preserve tracing privacy and reuse the same service.
Phase 5 has not started. No frontend or public chat/confirmation transport exists.

## 25. Recommended Manual Actions

Review this diff and acceptance evidence; commit only when explicitly requested.
For a specific uncertain action, use the scoped documented command with actual
owner-resolved identities:

```sh
APP_MODE=mock make recover ARGS='--mode mock --session SESSION_UUID --action ACTION_UUID'
APP_MODE=mock make recover ARGS='--mode mock --session SESSION_UUID --action ACTION_UUID --reconcile'
```

Use the matching configured mode; reconciliation performs provider reads only.
Review inconclusive candidates with the provider before preparing any replacement
action, and obtain a new explicit approval for any new payload. Never pipe consent,
retry UNKNOWN writes or delete owner volumes. No .env modification, paid model
request, live scheduling mutation, automatic commit or push occurred in Phase 4.
