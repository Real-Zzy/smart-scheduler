# Event Type Creation Verification

Date: 2026-11-29, America/New_York. Owner-authorized scope: new ordinary individual
event types with name, description, slug, default duration and allowed durations;
a complete preview and separate explicit confirmation; a total-count sidebar entry
with the same width as Generate Daily Summary.

## Implemented behavior

The panel contains Edit existing and New event type entries. New types use the same
shared conversation, durable Action Controller, immutable authorization and graph
resume as existing changes. Preparation and confirmation are separate requests.
Returned settings and ownership are verified through a fresh read before success.
No booking is created as a side effect. Known slug collisions fail preparation or
fresh pre-dispatch validation; the application never silently chooses a new slug.
A creation response ID is persisted before verification, and uncertain outcomes are
not automatically retried or resolved by adopting a similar-looking type.

The view N event type(s) label uses the provider's full catalog count, including
unsupported/non-editable types, and uses the singular only at one. Loading and errors
do not falsely display zero. The two sidebar actions share one full-width grid.

Migration 0003 extends only task/action kinds and column widths. Frozen revisions
0001/0002 and existing audit records are preserved. Downgrade refuses creation history.
The owner database and normal services are not migrated or restarted by this update.

## Verification boundaries

All tests use synthetic Mock state or HTTP-mocked provider responses. No actual
Cal.com type or real meeting is created, edited, rescheduled, cancelled or cleaned up.
No paid inference, trace export, credential change, commit, push or remote CI execution
is performed. Owner .env remains ignored, untracked and unstaged. Dependencies remain
unchanged. Earlier live evidence and model scores remain historical; the new intent
value has no paid-model quality claim. Form-based creation does not invoke inference.

See [architecture and failure boundaries](../architecture/event-type-creation.md).

## Actual local checks

| Check | Actual result |
| --- | --- |
| make check | PASS: 264 offline tests, Ruff lint/format, strict mypy, Markdown/repository checks and frozen 50-case dataset validation |
| PostgreSQL/Redis integration | PASS: 137 tests using dedicated disposable services; two existing Redis dependency deprecation warnings |
| Frontend quality | PASS: 43 unit tests, lint, formatting, types and production build |
| Final-image browser suite | PASS: all eleven scenarios in one run (1.9 minutes), including creation, rejection, reload, total-count changes and measured equal button widths |
| Isolated production images | PASS: 72 source/config hashes, 65 locked runtime versions, health, non-root runtime, empty external keys, no packaged .env, tracing guard, CLI help and served assets |

The twelve added integration cases cover separate confirmation and fresh verification,
request identity, rejection, expiry, duplicate slug before dispatch, UNKNOWN with or
without an actual Mock commit, preservation of a returned ID on verification failure,
checkpoint loss, workspace isolation, browser CSRF/session/hash checks, count changes
and downgrade refusal. No booking write is triggered by creating a type. HTTP-mocked
unit cases cover slug/draft validation, five-field allowlisting, version headers and
one POST after ambiguous responses. Frontend cases cover full previews, slug input and
0/1/multiple catalog counts. Frozen dataset validation is not a new model evaluation.


## Completion

PASS: 455 automated regressions (264 offline, 137 infrastructure, 43 frontend and
11 browser scenarios). The final exact isolated images pass source/asset matching,
health and privacy checks. Default checks used zero paid model requests and zero real
Cal.com operations. The first complete integration run passed 134 tests; after adding
receipt, workspace and migration boundaries, the final complete run passed 137 tests.
Initial development lint/type checks found formatting and test-selector option errors;
these were corrected before the recorded complete passing checks. No safety assertion
or required check was disabled.

Only isolated integration/acceptance containers are stopped after verification; their
volumes are retained. The owner services remain running on their earlier deployment,
with no owner migration. A later authorized rebuild can apply 0003 through normal
startup. Historical 0001/0002 remain unchanged; do not erase creation audit history
or delete volumes to downgrade.

[Structured verification evidence](../delivery/event-type-creation-evidence.json)
records exact source/test hashes and final image identities. No live creation
permission, real save verification, remote CI or new model-quality result is claimed.

Actual isolated Mock browser evidence using synthetic data:

![Complete creation preview and equal-width counted entry](../delivery/images/event-type-creation.png)

## Later owner-authorized deployment, 2026-11-29

The owner subsequently authorized rebuilding/restarting the normal frontend/backend
and applying migration 0003 through normal startup. This supersedes the earlier
not-yet-deployed note; the original Mock evidence retains its historical scope.

Normal startup upgraded the owner database from 0002 to 0003. Both expanded action
constraints and 17-character columns were verified. All five application tables
retained identical row counts and content digests across the restart; no private
rows or digests are published. PostgreSQL/Redis container identities and volume
mounts remained unchanged. The complete runtime environment, existing Live mode and
.env content/metadata were preserved without emitting credential values.

Both replacement services are healthy. The 72 packaged source/config hashes and
served frontend assets match current source. Verification used only local service
health/configuration, static assets and read-only database queries. No provider
operation, real event-type creation/edit, booking mutation or model call was invoked.
No commit or push occurred. This deployment does not verify live creation permission
or authorize any future save without its separate exact-preview confirmation.

## Later owner-authorized form simplification, 2026-11-29

New event type now shows Title, automatically suggested editable Booking URL suffix
and Duration (minutes). Advanced settings contains the optional Description and
Allow multiple durations switch. Single-duration mode sends the selected duration
as its only allowed choice. Multiple-duration mode retains the existing validation;
collapsing advanced settings retains draft values. Existing editing is unchanged.
The complete five-setting preview and separate explicit confirmation are preserved.
No backend, dependency or migration change is required.

Actual local verification for this follow-up:

| Check | Result |
| --- | --- |
| make check | PASS: 264 offline tests, lint, types, Markdown/repository checks, frozen dataset validation and formatting |
| make frontend-check | PASS: 46 unit tests, lint, formatting, types and production build |
| Isolated Mock browser regression | PASS: both creation and existing-edit scenarios (30.0 seconds), including collapsed advanced settings, editable generated URL, full advanced preview, basic single-duration preview, independent confirmation, reload and rejection |
| Repository review | PASS: whitespace checks; .env ignored, untracked and unstaged; no dependency or migration edits in this follow-up |

Browser checks used the existing isolated acceptance backend with verified Mock mode
and empty external keys, and a rebuilt isolated frontend. The normal owner services
were left running. Only isolated acceptance containers were stopped afterward;
persistent volumes were retained. The infrastructure integration suite was not
rerun for this frontend-only follow-up. Browser coverage here is the two relevant
scenarios, not a repeat of the historical complete eleven-scenario suite.

The previous image/source evidence above is historical and does not certify these
later frontend changes. Normal owner services are not rebuilt or restarted by this
follow-up. No real provider operation, model request, .env modification, commit or
push is performed.

## Simplified form deployment, 2026-11-29

The owner separately authorized rebuilding and restarting the normal frontend and
backend to deploy the simplified creation form. Both replacement services are
healthy, with served frontend assets matching the current local production build
and 72 packaged backend source/configuration hashes matching the checkout.

The complete runtime configuration and existing Live mode were preserved. The .env
file retained identical content and metadata and remains ignored, untracked and
unstaged. PostgreSQL and Redis retained their container identities and volume
mounts. Normal advisory-locked startup retained migration 0003; the five application
tables retained identical row counts and content digests across the restart.

Verification used local health/configuration endpoints, static assets and read-only
database checks. No real provider operation, event-type write, meeting mutation,
model request, commit or push was performed. The application is available at
http://localhost:3000. This deployment does not claim additional live UI acceptance.
