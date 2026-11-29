# Empty-Slot Diagnosis Verification

Date: 2026-11-29, America/New_York. Owner-authorized scope: read-only reasons after
book/reschedule returns no slots, with actual event-specific working hours, known
booking overlaps, short windows, exclusion of the rescheduled original and an honest
unknown result when evidence is insufficient.

## Implemented behavior

The existing empty-slot branch now runs the shared AvailabilityDiagnosticService and
returns all verified findings in English. It does not prepare or execute an action.
Specific and broad windows are distinguished: one overlapping booking is not presented
as proof that an entire search window is blocked. Failed/partial checks retain other
verified evidence and explicitly state what could not be verified. No verified blocker
means the exact reason is unknown, never an invented conflict or assumed 09:00–17:00.

Actual schedule binding comes from a fresh event-type detail read. A positive binding
selects the corresponding schedule; only explicit null selects default. Omission or
failure never falls back. The new schedule lookup is a finite versioned GET. Existing
editing/creation snapshots, authorization mechanisms and frozen migrations remain
unchanged. Read-only View working hours continues to show the default schedule only.

See [architecture, evidence categories and limitations](../architecture/availability-diagnostics.md).

## Actual local verification

| Check | Actual local result |
| --- | --- |
| make check | PASS: 301 offline tests, lint/format, strict mypy (75 source files), Markdown/repository checks and frozen 50-case dataset validation |
| Focused new Mock integration | PASS: all five new graph/web cases |
| Full dedicated PostgreSQL/Redis suite | PASS: 145 tests in 89.01 seconds; two existing Redis checkpoint dependency deprecation warnings |
| make frontend-check | PASS: 51 tests, lint, formatting, types and production build |
| Diff/security review | PASS: whitespace checks; .env ignored, untracked and unstaged; no dependency or migration edits in this follow-up |

The 22 added offline cases cover multiple simultaneous findings, event-specific hours,
explicit-null versus absent schedule binding, selected-schedule identity/ownership,
short windows, broad-window overlap wording, active/inactive/superseded records,
reschedule-original exclusion, partial/failed reads, split/adjacent periods, timezone,
midnight and ambiguous DST boundaries. The additional operation-map case uses the
existing parametrized endpoint contract test. HTTP-mocked reads verify endpoint
versions and never invoke a provider write.

The five new integration cases exercise the shared production graph and REST/SSE:
outside hours and unavailable reads without preparation; a real Mock overlap without
an extra action; exact original UID propagation/exclusion during rescheduling; no
extra diagnosis for nonempty slots; and matching diagnostic text in durable browser
history. The full suite also retains all existing approval, idempotency, reconciliation
and recovery cases. Only previously approved synthetic Mock bookings seed conflict
cases; there are no real provider writes or hidden real cleanup operations.

Initial development checks found import/formatting and strict typing issues, which
were fixed before the recorded passing final checks. No timeout, safety assertion or
quality gate was weakened. The default checks used no paid model or trace export.
Frontend code is unchanged; this follow-up did not rerun browser automation or build
container images. Earlier browser/image and model-quality results remain historical.


No .env, runtime mode, dependency or migration history is changed. No real schedule,
event type or booking is read or mutated. No model request, paid evaluation, trace
upload, automatic commit, push or remote CI is performed. Tests use HTTP mocks or
isolated Mock infrastructure, never owner databases. Owner services are not rebuilt
or restarted by this implementation task; prior image/source evidence is historical.

Cleanup completed: only the dedicated integration-test containers were stopped.
Their persistent volumes were retained; normal owner services were left running.

## Later owner-authorized deployment, 2026-11-29

The owner subsequently authorized rebuilding and restarting the normal backend and
frontend to deploy empty-slot diagnosis and the new Generate Daily Summary position.
The button is now below the selected agenda date/timezone and before booking results;
its selected-date behavior is preserved. That later layout change independently
passed frontend quality checks, all 51 frontend tests and the production build.

Both replacement services are healthy. All 75 packaged backend source/configuration
hashes match the checkout, served frontend assets match the current production build,
and local liveness/readiness endpoints return 200. Normal startup retained migration
0003 with no new migration required.

The complete runtime configuration and existing Live mode were preserved. The .env
file retained identical content and metadata and remains ignored, untracked and
unstaged. PostgreSQL and Redis retained their container identities and volume mounts.
All five application tables retained identical row counts and content digests across
the restart; private rows and digests are not published.

Deployment verification used local health/configuration, static assets and read-only
database checks only. No real working-hours, event-type or booking operation, model
request, automatic commit or push was performed. The application is available at
http://localhost:3000. This deployment does not independently verify real-account
schedule permissions or claim new live diagnosis/lifecycle evidence.
