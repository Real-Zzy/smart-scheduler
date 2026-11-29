# Event Type Editing Verification

Date: 2026-11-29, America/New_York. The owner authorized a scoped feature extension
and revised the earlier unsupported-duration wording to include available choices.

## Delivered scope

The Event types button opens an owned ordinary event-type editor. It supports name,
description, default duration and allowed durations. Review changes prepares a durable
before/after approval in the existing conversation; Confirm event type changes is a
separate explicit save. Rejection, stale snapshots and expiry do not save changes.
A verified save requires a fresh provider read. No booking endpoint is called by this
operation. The original architecture, providers, authorization/claim mechanism and
workspace isolation are retained; migration 0002 extends the existing action vocabulary.
No dependency was added, and frozen migration 0001 is unchanged.

Missing-duration responses now list available supported types and their duration
choices while explicitly saying they do not satisfy the requested duration. Selecting
another duration requires a new user request; no automatic shortening occurs.

## Verification boundaries

All execution tests use synthetic Mock scheduling and disposable databases. HTTP
adapter tests mock every Cal.com request, including PATCH. There were no paid model
calls, real Cal.com writes, real booking operations, owner-database migrations or
normal-service restarts. Owner .env is not modified. No commit or push is performed.
The browser editor uses typed form input rather than model-generated configuration.
The new intent value routes unstructured requests to the editor; updated extraction
schema behavior is not independently verified against a paid model. Earlier model
scores and live lifecycle evidence remain historical for their recorded source.

See [architecture and safety boundaries](../architecture/event-type-editing.md).

## Actual local checks

| Check | Actual result |
| --- | --- |
| make check | PASS: 248 offline tests, Ruff lint/format, strict mypy, Markdown/repository checks and frozen dataset validation |
| Real-service integration | PASS: 125 tests using disposable PostgreSQL/Redis and Mock scheduling; two existing Redis dependency deprecation warnings |
| Frontend quality | PASS: 38 tests, lint, formatting, types and production build |
| Final-image browser suite | PASS: all ten scenarios in one final run (1.7 minutes), including save, reject, reload and latest-preview controls |
| Isolated production images | PASS: 71 source/config hashes and 65 locked runtime versions; non-root runtime, empty external keys, no packaged .env, tracing guard, CLI help, served assets and health proxy |

Fourteen added integration scenarios cover explicit text/browser approval, CSRF and
session ownership, immutable request identity, stale snapshots, rejection, expiry,
UNKNOWN non-retry, preservation of existing Mock bookings and latest UID, workspace
catalog isolation, downgrade refusal with edit history, and lost-checkpoint preview
restoration. HTTP-mocked tests verify field allowlisting, ordinary-type restrictions,
endpoint versions, strict duration validation and no retry after ambiguous PATCH.

The first complete integration run passed 122 tests and failed two existing assertions.
One assumed a database row order without ORDER BY; the audit query now orders by
attempt number while preserving all assertions. The other assumed duration matching
used the advisory catalog cache; it now separately checks cached list reads and fresh
matching/constraint reads. The final complete run passed all 125 tests. An initial
browser-transport test also inherited a valid fixture CSRF header; the negative test
now supplies an explicit invalid header. No authorization check was bypassed.

Two initial editor-only browser attempts timed out on exact-label selectors for a
select containing options and a textarea containing an existing description. The
controls have correct accessible names; the test now locates their actual combobox,
textbox and spinbutton roles. The first full ten-scenario browser run passed. A final
readable optimistic confirmation label was then built and packaged verification
repeated against the exact final frontend image; final browser results are recorded
below. No application authorization behavior or safety assertion was relaxed.

## Operational limits

Configuration edits with UNKNOWN outcomes require manual review and are never retried
by booking reconciliation. Cal.com ownership/write permission and real-account save
semantics have not been verified live. Concurrent remote edits after the final snapshot
read remain outside any implemented provider compare-and-swap guarantee.

The normal owner services have not been replaced. A later owner-authorized rebuild
loads this feature and applies migration 0002 through the existing locked startup.
Do not downgrade 0002 after edit history exists or delete persistent volumes.


## Final completion

PASS: 421 automated regressions (248 offline, 125 infrastructure, 38 frontend and ten
browser scenarios). Final frontend lint/types/tests/build and the final packaged
source/assets/health/privacy checks pass. Frozen dataset validation covers fifty cases;
it is not a new workflow-evaluation score or real-model accuracy measurement.
The final diff and secret-pattern checks pass; .env is ignored, untracked and unstaged.
Only isolated acceptance/integration containers are stopped and their volumes retained.
No owner service, owner data, credential or dependency lock is modified by this update.

[Structured local evidence](../delivery/event-type-editing-evidence.json) records
source identities and final images. Existing phase reports and real-provider results
remain historical. No real event-type edit, live booking operation, paid inference,
trace upload, remote CI, automatic commit or push is claimed.

The screenshot below is actual isolated Mock browser evidence using synthetic data:

![Owned event type before-and-after approval](../delivery/images/event-type-comparison.png)

## Later owner-authorized deployment, 2026-11-29

After implementation verification, the owner separately authorized rebuilding and
restarting the normal frontend/backend and applying migration 0002. This supersedes
the earlier not-yet-deployed operational note, not the historical Mock test evidence.

The normal backend startup upgraded the database from 0001 to 0002 under the existing
migration lock. Both new constraints and widened columns were independently verified.
All five application tables retained identical row counts and content digests across
the restart; no private data or digests are published here. PostgreSQL/Redis container
identities and volume mounts are unchanged. Frontend/backend health, 71 packaged
source/config hashes and served frontend assets match the current application source.

The existing Live mode and complete runtime environment were preserved. The ignored
.env file retained its content and metadata; no credential value was emitted. No
Cal.com provider operation, event-type edit, booking mutation or model call was run.
No automatic commit or push occurred. Future Live edits still require separate
explicit approval of an exact preview; this deployment does not verify live writes.
