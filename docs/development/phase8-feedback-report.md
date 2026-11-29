# Phase 8 Owner Acceptance Feedback Fixes

Date: 2026-11-28, America/New_York. Scope: the owner's eight reported issues and
explicit arbitrary-date agenda selection. This supersedes the initial Phase 8
runtime verification for changed files; initial reports/evidence remain historical.

The later [second owner review](phase8-review2-report.md) records additional
authorized corrections and newer checks. Counts and image identities below describe
this first review revision.

## Changes

| Reported behavior | Implemented correction |
| --- | --- |
| Repeated conversation-restoration presentation | History is cached per conversation; initial restoration includes configuration loading, and background refresh retains the existing feed. New conversations are seeded as empty, not restored. |
| Homepage requires New conversation before typing | Composer is always present. First submission creates one session and sends once; creation/transport errors preserve the draft. Navigation during bootstrap cannot redirect its submission. |
| Duplicate booking review | New responses carry the durable approval action identity. The current preview appears inside its matching assistant message once; old previews are collapsed/read-only. Historical records without the new field retain a safe fallback. |
| Agenda limited to today | Native date picker accepts a chosen calendar date. Day and timezone are part of the query/cache identity. API validates date input and uses local midnight boundaries, including DST. Previous/next/Today remain shortcuts, not the only navigation. Daily briefing uses the selected day. |
| Live success connectivity text | Successful backend/provider labels are hidden in Live Mode. Live warning and actionable connectivity failures remain; model configuration remains available. |
| Recently booked meeting falsely absent | Explicit recent-booking checks read the conversation's latest provider-verified UID afresh, including replacements after rescheduling. No date-default list or new model call is needed for this bounded phrase. Ordinary empty lists state their actual range and timezone. |
| Duplicate cancellation review | Uses the same identity-bound, single-current-preview mechanism as booking/rescheduling. |
| Expired confirmation / ineffective history refresh | Deadline timer disables approval while idle. History refresh has progress, failure/success feedback and clears the old transport error only after successful reads. Expired previews offer preparation of a fresh preview, never automatic execution or reused consent. |

Periodic history polling exists, but the exact cause of the owner's recurring
initial-loading state was not uniquely established from the screenshots. The fix
removes the demonstrated initial-state flash and guards against background restore
presentation; it does not claim a diagnosed browser remount or infrastructure failure.
No owner credentials, private account details or supplied screenshots are committed.

## Safety and compatibility

Preparation is still inside the shared ConversationService, existing graph, Action
Controller and fenced PostgreSQL/Redis boundaries. An expired action remains expired;
a new action requires separate explicit approval. Target UID comes only from the
old authoritative payload and is re-read. Intended start time is retained as an
absolute local date/time, so crossing midnight does not reinterpret "tomorrow".
Availability is refreshed; a changed/unavailable slot cannot silently execute.

UNKNOWN, EXECUTING and RECONCILING never enter this expired-preview preparation path.
The uncertainty regression proves no second mutation dispatch. Candidate selection,
mode/workspace ownership, immutable hash and expiry enforcement remain intact.
No migration, dependency, model prompt or language-extraction contract changes.
The additive approval identity and expired-pending fields are browser response/context
contracts, not model-proposed identifiers. Historical response JSON remains readable.

## Verification

| Check | Actual result |
| --- | --- |
| Backend quality/offline tests | PASS: 215 tests, Ruff and strict mypy; final documentation checks recorded separately |
| Real PostgreSQL/Redis suite | PASS: 104 tests; two existing Redis dependency deprecation warnings |
| Frozen offline workflow evaluation | PASS: 50/50, zero model requests |
| Frontend quality | PASS: 30 unit tests, lint, formatting, types and production build |
| Final-image browser suite | PASS: all nine scenarios in one run (2.3 minutes) |
| Packaged source/runtime/privacy | PASS: 70 source/config hashes, 65 locked runtime versions, health, assets and tracing guard |

Five added infrastructure regressions verify fresh latest/replacement reads without
inference, expired cancellation/new consent, selected-date/DST API boundaries,
UNKNOWN non-retry and preservation of a booking date across midnight. Ten added
frontend regressions cover first-send/draft preservation, one current preview,
Live labels, quiet refresh, visible recovery feedback, arbitrary date selection and
idle expiration. Existing historical-preview tests now explicitly expand the collapsed
read-only preview and retain the assertion that it cannot authorize writes.

The browser lifecycle additionally starts directly from the homepage composer,
checks the exact owner-reported recent-booking question, selects an arbitrary agenda
date and a different empty date, and asserts one open booking/cancellation preview.
Existing durable three-approval/one-dispatch-per-action audits are preserved.

The production extraction prompt and IntentExtractionResult JSON schema are unchanged.
Phase 7.1 real-model scores remain historical measurements on their recorded source;
no paid evaluation was repeated or inferred for this application revision. Phase 8's
remaining Live browser, recording and release-commit CI gates remain owner-controlled.

## Final result

PASS: 358 regression tests (215 backend offline, 104 infrastructure, 30 frontend,
nine browser scenarios), plus fifty separate offline evaluation cases. Final packaged
and browser checks pass. The single-preview UI retains task plans when action reads
refresh; this reproduced display regression received its own unit test. Browser
selectors now name the chat composer because the native date picker is also a textbox;
bootstrap tests wait for the composer to be enabled before navigating. Historical
preview tests expand the collapsed card and still prove it cannot authorize writes.

Earlier runs exposed those issues and a bounded Docker CLI-help timeout. The corrected
full suite passes; unchanged backend CLI help passed on recheck. No assertions or
mandatory security checks were disabled. Current screenshots show one approval and a
chosen future date containing the actual synthetic booking. Initial Phase 8 screenshots
and source records remain historical; current identities and cleanup are recorded in
[feedback evidence](../delivery/acceptance-feedback-evidence.json).

No commit, push, owner-service restart, live scheduling, paid inference or trace upload
occurred. Owner .env, dependency locks, migration history and historical evaluation
artifacts remain unchanged. Only isolated test containers are stopped, preserving
volumes. The normal running application requires an owner-controlled rebuild/restart
to load the changes. Current-version Live acceptance is not claimed from Mock tests.
