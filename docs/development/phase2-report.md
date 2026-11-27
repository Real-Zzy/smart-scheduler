# Phase 2 Completion Report

Date: 2026-11-26, America/New_York. Scope: deterministic scheduling integration.
**Full Phase 2 acceptance: PASS — ACCEPTED.** The owner-supplied successful live
lifecycle resolves the prior verification blocker. Independently executed local
quality and real isolated infrastructure checks are recorded below. The updater
did not rerun live API requests or mutations. Phase 3 is ready for a separately
authorized start; no Phase 3 implementation has begun.

## 1. Executive Summary

Implemented typed SchedulingProvider, shared HTTPX CalClient, LiveCalProvider,
Redis-backed MockCalProvider, deterministic time utilities, account/event type/
availability/booking/cancellation/reschedule services and a minimal durable Action
Controller boundary. The controlled live lifecycle utility requires opt-in and
three independent human approvals. No new public mutation API or LLM integration
exists. Earlier independent GET checks verified profile, event types, a valid empty
booking list and slots. Owner-supplied terminal evidence now verifies an accepted
30-minute booking, occupied-slot exclusion, rescheduling to a linked replacement UID
and final cancellation. All eight required endpoint contracts have been exercised
against the real provider across those runs. Each mutation had an independent
action identity and explicit terminal approval. Owner-supplied live evidence is
distinct from checks independently executed during this documentation update.

## 2. Initial Repository Status

The checkout was clean at Phase 1 commit eb3b8cb. Read persistent instructions,
README, architecture, requirements/roadmap, prior reports, API records, relevant
ADRs and existing application/data/runtime/CI code. Baseline checks passed:
68 offline tests and 14 real PostgreSQL/Redis tests. Docker Engine 29.7.2 and
Compose v5.5.0 were available; isolated services became healthy. The private `.env`
was preserved and no legitimate prior project changes were discarded.

## 3. Files Created and Modified

| Area | Files |
| --- | --- |
| New domain/contracts | backend/app/domain/time.py; backend/app/schemas/scheduling.py |
| New integrations | backend/app/integrations/cal/{provider,client,contracts,errors,live,mock}.py |
| New services | backend/app/services/{account,event_types,availability,bookings,cancellation,rescheduling,mutation_execution,authorization,scheduling}.py |
| New unit tests | backend/tests/unit/scheduling/{test_client,test_time_and_services,test_smoke_and_factory}.py |
| New integration tests | backend/tests/integration/test_scheduling.py |
| New diagnostic | scripts/smoke_cal_lifecycle.py |
| Updated runtime/build | backend/app/core/resources.py; backend/Dockerfile; Makefile |
| Updated existing test | backend/tests/unit/test_resources.py adds cleanup setup for the new lifespan resource; existing assertions retained |
| Documentation | README, AGENTS, API reference/verification, canonical architecture status, requirements, roadmap, tooling and this report |

The original 68 offline tests and 14 integration tests remain passing. No
revision 0001, root dependency manifest or lockfile content was changed. Existing
read-only scripts/verify_cal_api.py and make verify-api behavior are preserved.

## 4. Dependency Changes

None. Existing Python 3.13, HTTPX, Pydantic, SQLAlchemy, Redis, Pytest/respx and
checkpoint dependencies suffice. No package, infrastructure image or framework
was upgraded/downgraded. The root uv lock remains reproducible and unchanged.
No OpenAI SDK, frontend package, mock LLM or additional state store was introduced.

## 5. Scheduling Provider Architecture

SchedulingProvider defines eight finite typed methods. LiveCalProvider normalizes
external envelopes into immutable application models; MockCalProvider implements
the same port using mode/session-isolated Redis data. Resources.scheduling owns
central selection and shared client shutdown. Read-only service construction can
omit a session binding; mutation execution requires a server-selected binding plus
matching durable session/mode ownership. No fallback switches modes on failure.
No raw adapter mutation method is exposed as an Agent tool or public HTTP route.

## 6. Cal.com Client Implementation

CalClient reuses an HTTPX AsyncClient with explicit connect/read/write/pool timeouts,
fixed configured HTTPS host and /v2 prefix, a finite operation map, strict safe path
UIDs, disabled redirects/proxy inheritance and request correlation. Bodies are
serialized by typed adapter methods, never user-selected URLs/methods.

Safe transient GETs have up to two retries, exponential jitter and a 30-second total
budget. Supported Retry-After seconds/date values are honored; an excessive delay
ends the request rather than retrying early. Invalid/auth/permission/known permanent
failures are not retried. Mutation requests get exactly one transport attempt.
Timeout, interruption, redirects, 408/5xx and malformed successful mutation responses become
UncertainMutation, without leaking raw body, headers, URLs or exception details.
Unknown 4xx rejection remains distinguishable. HTTP 400 is not assumed to be 409.

## 7. Endpoint Contract Verification

Rechecked all eight official Cal.com API v2 endpoint contracts. Versions are
unchanged: profile has none specified, event types 2026-06-12, booking list
2026-05-01, detail/create/cancel/reschedule 2026-02-25, slots 2024-09-04.
The [API reference](../api/cal-api-reference.md) links each official source.
Direct shell fetching of public docs returned 403; the available web documentation
tool supplied the current contracts, so this did not block implementation.

Minimal external schemas ignore unrelated fields and reject malformed required
fields, unknown statuses and naive timestamps. Booking fields use the current
system/custom discriminators; slots explicitly request format=range. List pages
require strict hasMore/nextCursor metadata. Nonempty detail/mutation parsing is
HTTP-mock verified and now covered for the ordinary live test by owner-supplied
evidence. This does not verify every provider variant or error condition.

## 8. Business Service Implementation

AccountService retrieves validated identity and timezone, using configured fallback
only for missing timezone. EventTypeService lists/matches real IDs, alternative
durations and supported ordinary event constraints, returning explicit alternatives
when no match exists. Account/event caches use mode/session/account keys and 60/120s
TTLs; fresh mutation checks bypass caches. Availability always performs fresh
provider queries, validates durations/windows and sorts/deduplicates actual slots.

BookingService retrieves owned bookings and walks bounded cursor pages across
requested statuses, deduplicating and reporting partial results. It filters
half-open overlaps locally instead of forwarding exclusionary afterStart/beforeEnd.
Upcoming/recurring/unconfirmed provider anchors limit arbitrary-window completeness
and are explicitly flagged. A page cap, repeated cursor or later provider failure
never becomes a falsely complete empty schedule.

Cancellation reuses Booking retrieval and rejects unsupported event variants.
Rescheduling reuses Booking and fresh Availability with bookingUidToReschedule;
it uses the dedicated endpoint and preserves verified replacement UID linkage.
Read and mutation results retain mode and actual booking status, including pending.
No local production bookings/event-types/availability tables were added.

## 9. Timezone and Validation Behavior

Aware UTC datetimes are used internally. ZoneInfo validates IANA names; explicit
wall-time conversion rejects nonexistent times and requires fold selection for
ambiguous times. Day bounds reflect DST days of 23/25 hours. Ranges must be ordered,
availability windows are bounded to 31 days and writes require future starts.
Clock injection makes tests and mock availability deterministic. Natural-language
time parsing and contextual booking resolution are not implemented.

Supported writes target ordinary individual non-recurring/non-seated event types.
Payment, instant meetings, email-code flows, group scheduling and unsupported
required system fields fail safely. Required scalar custom field presence and
supported durations are checked; Cal.com remains authoritative for remaining
calendar/location/field-choice and scheduling rules. No conflict/boundary bypass
flags are sent. Provider variants outside the supported subset are not guessed.

## 10. Mutation Authorization and Idempotency

Preparation validates actual scheduling facts and persists the immutable typed
request, account identity and material booking snapshot. Trusted terminal approval
previews action/hash/expiry and requires CONFIRM plus the exact action UUID. Piped
input and generic yes/confirmed flags do not authorize application execution.
Rejection records REJECTED. No connection or transaction spans human input.

Execution validates server-bound session, mode, identity, payload hash and expiry,
atomically claims the existing approved action and commits before external work.
It then refreshes facts/availability, records a correlated dispatch-intent attempt
in its own transaction, and sends one mutation with no database transaction open.
A pre-dispatch conflict/change records known FAILED with dispatched=false. Definite
provider rejection is FAILED; uncertain dispatch results are UNKNOWN. Result audit
metadata is allowlisted, not a provider payload mirror.

Twelve simultaneous application execution attempts produce one provider call and
one successful claimant; the other eleven are rejected. A separate connection
observes committed EXECUTING and the attempt before dispatch. Wrong ownership,
mode, hash, arbitrary IDs, expired/superseded/rejected actions and cross-session
service reuse cannot execute. Repeated execution and UNKNOWN cannot reclaim.
A crash after claiming leaves a non-reclaimable EXECUTING record for future stale
recovery; automatic reconciliation remains Phase 4. No strict external exactly-once
guarantee is claimed. Existing schema/state-machine primitives are reused.

## 11. Mock Provider Behavior

Redis state is calpilot:mock:scheduler:<session-UUID>, distinct from live caches.
Its empty initial booking set, synthetic account and three event types are stable;
one type has 15/30/60-minute options and another is deliberately unsupported.
UTC weekday 09:00–17:00 windows with quarter-hour starts are generated relative to
the injected/current clock, rather than expiring fixed demo dates.

Create/list/get/reschedule/cancel form a coherent lifecycle and update availability.
Reschedule deliberately returns a replacement UID and links old/new bookings.
Atomic compare-and-set prevents lost updates and conflicting reservations even
without a lock lease. State survives provider instances and Redis persistence until
explicit per-session reset; reset never touches live keys. Only synthetic fixtures
are seeded. No external HTTP call or credential is needed, and application writes
use the same durable authorization path as Live Mode.

## 12. Automated Test Results

The table initially records implementation-stage runs; the final documentation
update rerun is recorded separately below. Existing source and tests, including
three intervening offline live-contract cases and one real-infrastructure regression
case, were preserved without edits.

| Exact executed command | Exit | Observed result |
| --- | --- | --- |
| UV_CACHE_DIR=/private/tmp/calpilot-uv-cache make check (baseline) | 0 | 68 offline tests and existing quality checks passed |
| UV_CACHE_DIR=/private/tmp/calpilot-uv-cache make test-integration (baseline) | 0 | 14 real-service tests passed |
| UV_CACHE_DIR=/private/tmp/calpilot-uv-cache make check | 0 | 125 offline tests passed in 1.74s; strict mypy for 37 files, Ruff, Markdown, repository checks and formatting for 51 files passed |
| UV_CACHE_DIR=/private/tmp/calpilot-uv-cache uv run --locked mypy | 0 | Strict typing passed for 37 backend/script files |
| UV_CACHE_DIR=/private/tmp/calpilot-uv-cache uv run --locked ruff check . --fix --output-format concise | 0 | Final source lint passed after routine fixes |
| UV_CACHE_DIR=/private/tmp/calpilot-uv-cache make test-integration | 0 | 34 integration tests passed in 9.91s; original 14 preserved |
| make build | 0 | Final backend image built as calpilot-backend:local |
| UV_CACHE_DIR=/private/tmp/calpilot-uv-cache uv lock --check --offline | 0 | Lock valid; 92 packages resolved without dependency changes |
| git diff --exit-code -- scripts/verify_cal_api.py backend/migrations/versions/0001_application_foundation.py pyproject.toml uv.lock | 0 | Original read-only verifier, frozen migration and dependency files unchanged |

Final documentation update, independently executed checks (not live API evidence):

| Executed command / check | Exit | Observed result |
| --- | --- | --- |
| UV_CACHE_DIR=/private/tmp/calpilot-uv-cache make check | 0 | 128 offline tests passed in 1.81s on the final rerun (initial run 2.16s); mypy 37 files, lint, Markdown, repository checks and formatting 51 files passed |
| docker version --format '{{.Server.Version}}' | 0 | Docker Engine 29.7.2 available |
| docker compose version | 0 | Docker Compose v5.5.0 available |
| make integration-up | 0 | Existing isolated PostgreSQL/Redis services became healthy; owner .env and volumes not used |
| UV_CACHE_DIR=/private/tmp/calpilot-uv-cache make test-integration | 0 | 35 passed in 12.12s, no skips; two existing upstream checkpoint deprecation warnings |
| git check-ignore .env | 0 | .env is ignored |
| git ls-files -- .env | 0 | Empty output: .env not tracked |
| git diff --cached --name-only -- .env | 0 | Empty output: .env not staged |
| git diff --check | 0 | No whitespace errors in the final Git diff |
| git diff --exit-code -- backend/migrations pyproject.toml uv.lock | 0 | Frozen migrations and dependency files unchanged |
| make integration-down | 0 | Only the isolated services started for validation were removed; owner services and volumes untouched |

This update changes documentation only. Existing implementation changes remain
uncommitted and are preserved. No source, provider interface, authorization
mechanism, dependency or migration change was needed. No live request was executed.

New offline tests cover all operation paths/versions, authentication/errors,
read retries/Retry-After, timeout/interruption, no write replay, redirects, schema
validation, cursor metadata, partial pages, deduplication, overlap, timezone/DST,
mode selection and diagnostic gates. Real-service tests add the complete shared
lifecycle, durable approval/claim ordering, duplicate concurrency, uncertainty,
fresh conflicts, changed bookings, unsupported events, mock isolation/reset and
catalog freshness. The controlled smoke utility is exercised with a mock provider
and real durable actions, including stopping after uncertainty without cleanup.

An added status-anchor test initially exposed a missing BookingFilter import;
that import was corrected and the full offline suite passed. Final review also
classified mutation redirects as uncertain and added regression coverage.
Git diff whitespace checks passed; the private .env is ignored, untracked and
unstaged. Final documentation links, diagram inventory and secret-pattern checks
passed. No unrelated changes or new dependencies were found in the final review.
No coverage percentage, performance benchmark or remote CI success is claimed.

## 13. Real PostgreSQL and Redis Integration Results

PASS: the final documentation update independently reran all 35 tests against
dedicated PostgreSQL 17.10 and Redis 8.2.3; exit 0 in 12.12s. The earlier
implementation-stage run passed 34 tests before one intervening regression case.
The fixture creates and drops only its own uniquely named database, checks real upgrade/repeat/check/
downgrade/re-upgrade, and never touches an owner database. Mode isolation,
transactions, constraints, claims, Redis TTL/ownership and official checkpoint
behavior remain verified. External scheduling is mocked; no real Cal.com/OpenAI
requests occur in automated tests.

Two existing upstream AsyncRedisSaver connection-factory deprecation warnings
remain non-blocking; they were not suppressed or addressed with an unnecessary
package upgrade. There are no silently skipped required integration tests.

## 14. Live Cal.com Verification Results

PASS. Earlier independent GET diagnostics returned exit 0: profile/event types/
bookings/slots returned HTTP 200 with the expected versions. The booking list was
empty at that time; the missing UID was a historical limitation, now resolved.

The final live lifecycle evidence is owner-supplied, not a rerun by this updater.
Real slots were retrieved; creation followed the first explicit terminal approval
and independent action identity. original_booking_uid was retrieved with accepted
status for November 30, 2026, 13:00–13:30 EST (18:00–18:30 UTC). The subsequent
availability query excluded that occupied slot.

A second independent action and approval authorized rescheduling to
14:00–14:30 EST (19:00–19:30 UTC) on the same date. The provider returned
replacement_booking_uid, different from original_booking_uid. Replacement retrieval
verified the expected start/end, accepted status and a previous-UID relationship
to original_booking_uid. A third independent action and explicit approval then
authorized cancellation of replacement_booking_uid. Final retrieval verified
cancelled status, and the utility returned:

```json
{
  "status": "VERIFIED",
  "final_booking_status": "cancelled"
}
```

All eight required contracts have now been exercised against the real provider
across the earlier reads and owner-run lifecycle. Numeric mutation HTTP codes and
the exact execution timestamp were not supplied; none are invented. The former
live verification blocker is resolved. Only sanitized UID labels are retained.
See [API verification](../api/cal-api-verification.md) for the evidence record.

## 15. Docker and CI Status

Historical implementation evidence, not a new image build during this
documentation update: PASS, the image builds with unchanged locked dependencies and a non-root
runtime; the gated operator utility is explicitly copied into the image. Image ID:
sha256:55a7130c3f6d72aef340df1d3e4e96a30db2f4f61241f59c3c7ab81a966e586d.
An isolated calpilot-phase2-acceptance Compose project used synthetic configuration
and an alternate loopback port, without loading the owner's .env. All three
containers became healthy with the final image. GET /api/v1/health/live and
GET /api/v1/health/ready returned 200; readiness verified PostgreSQL, Redis and the
official checkpoint. An initial manual probe used the wrong /health path and
returned 404; the documented /api/v1/health routes passed. Inside the image,
UID 10001 and absence of /app/.env were verified. The packaged diagnostic --help
returned 0; missing opt-in and non-terminal mutation invocation both returned 2
before provider initialization. Isolated validation containers were then stopped
without deleting persistent volumes. Existing
three GitHub Actions jobs are preserved. Their existing test discovery includes
new Phase 2 suites; the live diagnostic is not invoked by CI or make check.
No actual external secrets are needed in CI. No frontend/cloud/CD job was added.
Remote workflow execution and diagram visual rendering remain NOT_TESTED.

## 16. Security Verification

During implementation, the updater accessed credentials only internally for
explicit GET diagnostics from ignored configuration; none were printed, modified or committed. Domain/transport errors
retain stable codes and optional HTTP status, never private bodies or headers.
The configured host, fixed operation map and UID validation prevent arbitrary URL
execution. Mock Mode initializes no live HTTP pool and never falls back to it.

Claims and attempts commit before HTTP. Human input occurs outside transactions.
Only the winner can dispatch; Redis locks cannot authorize or override it. The
interactive utility requires real terminal input before every exact operation and
never performs hidden cleanup. Potential active/uncertain test bookings stop the
lifecycle and require owner intervention. The owner subsequently created, moved
and cancelled the dedicated test booking through three separately approved actions.
No live requests or mutations were rerun during this documentation update.
No commits, pushes, owner configuration changes or owner volume deletions occurred.

## 17. Architecture Deviations

None. The minimal deterministic Action Controller boundary is explicitly required
for Phase 2 and reuses Phase 1 repositories/states/transactions. Mock scheduling
uses the existing Redis instance, not a second authoritative live database.
A Cal-only diagnostic settings subclass avoids requiring an unused OpenAI key;
normal application Live Mode settings remain unchanged. No frozen migration or
dependency decision was silently rewritten. All sixteen Mermaid diagrams remain.

## 18. Known Issues and Blockers

No remaining Phase 2 acceptance blocker: the supplied live lifecycle evidence
resolves the prior gate. Evidence covers an ordinary 30-minute booking, not all
provider variants, permission scopes or notification-delivery behavior.

Minor future presentation improvements are to display slots in the selected user
timezone rather than only UTC and emit an explicit structured rescheduling success
event before subsequent operations. Neither expands this update's scope or blocks
acceptance. Advanced event variants, non-scalar custom fields, public confirmation endpoints and automatic uncertain-
outcome reconciliation are outside this implementation. Listing is intentionally
bounded and reports incompleteness, including documented provider status anchors.
Successful attempt audit rows record business outcome/UID/status; HTTP codes are
retained on errors where available, not invented for successful normalized results.

## 19. Acceptance Criteria Matrix

| Criterion | Status | Evidence |
| --- | --- | --- |
| Reusable asynchronous client | PASS | One shared HTTPX client; resource cleanup tests |
| Eight required contracts | PASS | Earlier live GETs plus owner-supplied complete live lifecycle |
| Per-operation versions | PASS | Exact header tests and actual GET observations |
| Validated response schemas | PASS | Required fields/timestamps/statuses validated; extras ignored |
| Bounded pagination | PASS | Cursor, dedup, cap, status and partial-result tests |
| Normalized errors | PASS | Sanitized distinct exceptions; unknown rejection preserved |
| Safe read retries | PASS | Budget, transient retries and Retry-After tests |
| No blind mutation retries | PASS | One transport attempt; uncertain outcomes durable |
| Account retrieval | PASS | Mock tests and actual typed live profile GET |
| Event retrieval/matching | PASS | Actual schema GET, duration/alternative/unsupported tests |
| Availability retrieval | PASS | Actual range GET and deterministic mock tests |
| Booking listing | PASS | Actual empty list plus mocked nonempty/pagination cases |
| Creation | PASS | Authorized shared-service mock lifecycle; live verification separate |
| Cancellation | PASS | Owned/supported target, fresh snapshot and lifecycle tests |
| Rescheduling | PASS | Dedicated operation, fresh slots, replacement UID tests |
| Independent of LLM | PASS | No OpenAI or production Agent integration |
| Provider-grounded outcomes | PASS | Actual booking status and UID preserved; malformed writes uncertain |
| Durable action required | PASS | Explicit approved action and session-bound service |
| PostgreSQL claim authority | PASS | Real committed-claim and 12-way application execution tests |
| Fresh write validation | PASS | Conflicting/changing facts produce no external dispatch |
| Duplicate dispatch prevention | PASS | One provider mutation for twelve execution attempts |
| UNKNOWN preservation | PASS | Durable status/error/attempt and replay rejection |
| Mode isolation | PASS | Shared policies and separate mock/session/account namespaces |
| No uncontrolled mutation HTTP API | PASS | Only existing health routes remain |
| Credential-free mock mode | PASS | No HTTP client or external key requirement |
| No external mock HTTP | PASS | Mock provider has no transport; tests do not contact providers |
| Four shared mock operations | PASS | End-to-end authorized lifecycle |
| Coherent mock state | PASS | Availability, replacement, persistence, conflicts and reset tests |
| Synthetic data documented | PASS | Dedicated profile, windows, example.com fixtures and namespaces |
| Existing tests preserved | PASS | All original 68 offline and 14 integration cases pass |
| New unit tests | PASS | 60 additional offline cases pass, including intervening contract regressions |
| New real integration tests | PASS | 21 additional scheduling safety/lifecycle cases pass |
| Ruff / formatting / mypy | PASS | Independent final documentation-update checks in section 12 |
| Docker build | PASS | Historical implementation-stage local image build; not rerun in this update |
| Lockfile validity | PASS | No dependency changes; locked commands used |
| Credential-independent CI | PASS | Existing jobs discover new tests; smoke excluded |
| English-only authored content | PASS | Source/docs reviewed; user/external data not language-restricted |
| Accurate documentation | PASS | Mock, documented and actual live behavior separated |
| Approved live attendee/event type | PASS | Owner-supplied completed dedicated test |
| Real booking creation | PASS | Owner-supplied first approval and accepted booking retrieval |
| Real booking retrieval | PASS | Owner-supplied original, replacement and final detail retrieval |
| Observed availability change | PASS | Owner-supplied post-creation query excluded the occupied slot |
| Real reschedule | PASS | Owner-supplied second approval, new times and linked replacement UID |
| Real cancellation | PASS | Owner-supplied third approval targeting replacement UID |
| Real final status verified | PASS | Owner-supplied cancelled status and VERIFIED utility result |
| Separate live human approvals | PASS | Three independent action identities and explicit terminal confirmations |
| Sanitized live lifecycle record | PASS | Only sanitized UID labels, times and statuses retained |
| Full Phase 2 acceptance | PASS | Owner-supplied live evidence and final independent local checks |

## 20. Phase 3 Readiness

PASS: Phase 2 is accepted and the deterministic services are ready for Phase 3
planning and a separately authorized implementation. Do not advance automatically.
Future conversational context must adopt the latest verified booking UID following
rescheduling and preserve previous-UID linkage as history. All writes must retain
the existing immutable-action, ownership, expiry, human approval, PostgreSQL claim,
fresh validation and UNKNOWN policies. No conversational interpretation, Agent
tools, production graph, OpenAI, React, SSE or advanced reconciliation was added.

## 21. Recommended Manual Actions

No additional live mutation or cleanup is required for Phase 2 acceptance: the
final test booking was verified cancelled. Do not rerun the lifecycle as part of
this documentation update. Any future live diagnostic requires a new designated
test and separate terminal approval for every mutation; see README for the
command template. Keep private terminal previews and identifiers out of Git.

The owner may separately authorize Phase 3. Carry forward the latest-UID rule and
record the two minor presentation improvements for future work. Remote CI and
diagram rendering remain NOT_TESTED; do not infer them from local checks. No
automatic commit, push or publication is authorized by this acceptance update.
