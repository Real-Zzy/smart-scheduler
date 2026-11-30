# Phase 8 Second Owner Review Corrections

Date: 2026-11-28, America/New_York. Scope: the owner's second review, excluding
streaming changes as explicitly requested. Earlier verification remains historical.

## Implemented behavior

- Agenda shows `Time zone: America/New York`. Display labels replace underscores
  with spaces; IANA identifiers remain unchanged in configuration and calculations.
- Slot suggestions explicitly invite another start time and time zone through chat.
  Actual availability still requires verification before preparing a preview.
- Approval details show separate rows for start, end, duration with minutes, attendee,
  email, guests and applicable custom fields. Empty fields are omitted. The top-level
  time zone is not repeated for an attendee in that same zone. Different attendee
  time zones remain visible. The duplicate expiration row is removed; the existing
  expiry notice, deadline timer and server validation remain.
- Cancellation and rescheduling place original meeting details in a nested card.
  Rescheduling displays the proposed schedule separately.
- An exact whole user turn `confirm cancel` authorizes only a current cancellation.
  Both existing authorization gates validate the operation. Quoted, negative,
  hypothetical or extended text cannot authorize it. Existing identity, hash,
  session, mode, expiry and atomic execution checks remain authoritative.
- Redisplaying a pending preview retains its durable approval identity. The latest
  matching assistant message owns its controls; earlier previews become read-only.
  Redisplay does not renew expiry or create a replacement action.
- The summary button is named `Generate Daily Summary` and retains its selected-date
  behavior.

Streaming transport, the conversation hook and the live model adapter match the
previous acceptance source hashes. No streaming response change was implemented.

## Verification

Results below were independently executed locally with synthetic data only.

| Check | Actual result |
| --- | --- |
| Backend quality | PASS: Ruff, strict mypy, formatting and 223 offline tests |
| PostgreSQL/Redis integration | PASS: 106 tests; two existing Redis dependency deprecation warnings |
| Frontend quality | PASS: lint, formatting, types, 34 unit tests and production build |
| Final-image browser suite | PASS: 9/9 in one final run (2.6 minutes); three independent approvals, one dispatch per action and replacement booking verified cancelled |
| Offline workflow evaluation | PASS: 50/50, zero model requests |
| Isolated production images | PASS: 70 source/config hashes, 65 locked runtime versions, empty external keys, non-root runtime, tracing guard, CLI help, served assets and health proxy |

The added backend regressions exercise operation-scoped consent, rejected quoted
consent, preservation of redisplayed action identity and successful Mock cancellation
through the shared text-approval path. Frontend regressions verify field structure,
readable time zones, nested original meeting details and transfer of controls to the
latest matching message. Browser verification is recorded in the final evidence.

The first offline evaluation attempt lacked local service access under restricted
execution and returned BLOCKED; its authorized isolated-service rerun passed. The first
packaged health check ran before startup completed; the bounded startup succeeded and
the subsequent full packaged check passed. Neither required an application change. The initial browser run passed eight
scenarios; the lifecycle scenario exceeded its 12-second post-double-click wait
while a subsequent turn was still processing, with creation already shown as
successful. Its completion wait is now bounded at 30 seconds and the complete
lifecycle at 120 seconds. Approval and one-dispatch audit assertions are unchanged.

No paid inference, real scheduling call, owner-service restart, trace upload, commit
or push was performed. Dependencies, frozen migration history and owner .env remain
unchanged. Current-version Live acceptance is not inferred from Mock results.


## Final result

PASS: 372 regression tests (223 backend offline, 106 real infrastructure, 34 frontend,
nine browser scenarios), plus fifty separate offline workflow evaluation cases.
The complete browser lifecycle verifies the new slot hint, nested rescheduling and
cancellation sections, and controls attached to the latest redisplayed preview.
The existing three independent approvals, single-dispatch audit, replacement UID and
final cancelled-state checks all pass. Existing streaming scenarios also pass unchanged.

The final diff contains the scoped presentation/consent corrections and their tests;
pre-existing owner changes are preserved. No dependency, migration or unrelated source
change was introduced by this review. Owner .env is ignored, untracked and unstaged.
Only the isolated acceptance and integration containers are stopped; their volumes
are retained. Normal owner services were not restarted or replaced, so loading these
changes there requires a separate rebuild/restart. See the
[second review evidence](../delivery/review2-evidence.json) for the verified images
and source hashes. Live browser acceptance and remote CI are not claimed.

A later, separately authorized [event-duration prompt correction](phase8-event-duration-feedback.md)
clarifies missing compatible types and restricts offered alternatives. Its checks are
recorded separately; this report's image/source identities remain historical.

## Later start-time display correction and deployment, 2026-11-29

The owner reported a duplicate Start time in approval details. Equivalent additional
start_time values now reuse the canonical full date/time row. Different values remain
visible as Additional field: Start time, so presentation never hides a conflicting
value or changes the immutable payload. All 55 frontend tests, quality checks and the
production build passed for this correction, including equivalent local/offset times,
original/replacement sections and preservation of different custom-field values.

The owner separately authorized rebuilding/restarting the normal frontend/backend.
Both replacement services are healthy. The 75 packaged backend source/configuration
hashes and served frontend assets match the checkout/current production build, and
local health endpoints return 200. Existing Live mode and complete runtime settings
were preserved. The .env file retained identical content and metadata and remains
ignored, untracked and unstaged. PostgreSQL/Redis container identities and volume
mounts are unchanged; all five application tables retained identical row counts and
content digests. Normal startup retained migration 0003, without a new migration.

Deployment verification used local health/configuration endpoints, static assets and
read-only database checks. No real working-hours, event-type or booking operation,
model request, automatic commit or push was performed. Private rows/digests are not
published. This does not claim new Live approval/lifecycle testing or remote CI.

## Later E2E booking-date query correction, 2026-11-29

The owner supplied a CI failure at the final listing assertion of the reload/stale
approval test. That scenario booked next Monday explicitly in UTC, then queried
next week in a new conversation using its local timezone. Fixed-clock regressions
reproduce a valid exclusion when UTC is already Monday and New York is still Sunday;
the supplied CI log alone does not establish its actual execution timestamp.

The two related browser scenarios now capture the successful creation response and
query its actual UTC calendar date with an explicit UTC timezone. Returned UID,
start, end and status must match the created booking in a new durable assistant
message, and its booking card must appear in the latest response. Generic fixture
title presence is no longer the identity assertion. Agenda date selection also uses
the created booking's actual start and the session timezone instead of reconstructing
next Monday from the test runner's current date. Original approval, reload, stale
preview and lifecycle assertions and timeouts are retained.

Three new offline cases exercise actual Mock language extraction, temporal resolution
and BookingService filtering under fixed winter/summer week-boundary clocks and an
aligned-week control. The explicit-date query returns the exact synthetic booking;
relative-week queries preserve their intended local-time semantics. Matching isolated
graph regressions use one owned Mock workspace shared by two conversations and
require the same UID after switching to America/New_York. No production behavior,
clock defaults, dependencies or migrations are changed by this test correction.

Actual checks: make check passed 304 offline tests and its quality/dataset-validation
gates; make frontend-check passed 55 tests, lint, formatting, types and production
build. The three new offline regressions passed. Docker-backed verification was
initially blocked: the test-service startup stalled, docker info exceeded a 12-second
bound, and a direct local Engine ping exceeded six seconds. Only the stalled
test-start command was terminated; no owner container was stopped or restarted by
that attempt. The owner subsequently restarted Docker Desktop, resolving this blocker.
The fresh local results below supersede the earlier pending verification status;
no remote CI rerun is claimed.

The .env file remains ignored, untracked and unstaged. No real provider or model call,
real meeting mutation, owner database change, commit or push was performed.

### Resumed integration verification

After the owner restarted Docker Desktop, bounded read-only checks passed for Docker
Engine 29.7.2 and Compose 5.5.0. The dedicated disposable PostgreSQL/Redis services
became healthy. All three new production-graph integration regressions passed in
10.80 seconds: winter UTC/New York week boundary, summer week boundary and aligned-week
control. They verify exact booking identity across conversations with explicitly
dated UTC queries. This run targets the three new integration cases; it is not a
claim that the full historical infrastructure suite was rerun.

### Complete E2E verification

The isolated acceptance stack was rebuilt from current source and verified as Mock
Mode with empty external keys and no packaged .env. All four services were healthy;
75 packaged source/configuration hashes and all three served frontend assets matched
the checkout and current production build. Dedicated integration services were stopped
before browser execution to avoid overlapping infrastructure load.

The complete Chromium suite passed all twelve scenarios in one run (1.2 minutes),
including the originally failing reload/stale-preview scenario, which passed in
2.3 seconds. The actual-date query checks the created UID, start, end and accepted
status in a new durable response and the latest visible booking card. The complete
lifecycle, independent approvals, UNKNOWN recovery, event types, working hours,
responsive layout, SSE/security and conversation-switch isolation scenarios also
passed. No additional code correction, timeout increase, assertion removal or test
retry was needed during this resumed verification.

Only isolated test containers were stopped after verification; volumes were retained.
Normal owner services were not rebuilt, stopped or reconfigured by this task. The
.env file remains ignored, untracked and unstaged. No real provider/model operation,
real meeting mutation, automatic commit or push was performed. These are independently
executed local Mock results, not new Live acceptance or observed remote CI results.
