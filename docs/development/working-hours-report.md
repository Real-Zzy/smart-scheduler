# Read-only Working Hours Verification

Date: 2026-11-29, America/New_York. The owner authorized a view of their working
hours, without a CalPilot editor for those hours.

## Implementation

The agenda sidebar now contains View working hours. It opens without creating a
conversation and shows the default provider schedule, its timezone, Monday–Sunday
hours, multiple intervals and returned date overrides. Unavailable days are explicit.
Names/external content retain their language; authored UI and documentation are English.

The endpoint is guarded by the existing browser workspace controls and exposes no
owner/account/schedule IDs. Fresh owner/mode/default checks fail closed. Null schedules,
provider failures and malformed data never use the local daily-summary 09:00–17:00
configuration as a substitute. The dialog explains event-specific differences and
that working hours do not prove a bookable slot. There is no edit/save control.

Mock hours are Monday–Friday 09:00–17:00 UTC, consistent with the existing synthetic
slot generator; a real schedule uses its own returned timezone. The single new live
port is a bounded GET /v2/schedules/default with version 2024-06-11. This contract is
documentation-derived and HTTP-mocked, not independently verified on the owner account.

## Verification

| Check | Actual local result |
| --- | --- |
| make check | PASS: 278 offline tests, Ruff lint/format, strict mypy (74 source files), Markdown/repository checks and frozen 50-case dataset validation |
| make frontend-check | PASS: 51 frontend tests, lint, formatting, types and production build |
| Dedicated PostgreSQL/Redis integration | PASS: 140 tests; two existing Redis checkpoint dependency deprecation warnings |
| Isolated Mock browser scenarios | All twelve verified: nine passed in the initial suite; the three initial advanced-workflow timeouts passed a separate unchanged targeted rerun (41.3 seconds) |
| Packaged isolated images | PASS: all four services healthy, empty external keys, no packaged .env, 74 source/config hashes and all three served frontend assets match current local builds |
| Repository review | PASS: whitespace checks; .env ignored, untracked and unstaged; dependencies and migration history unchanged by this extension |

The first browser run overlapped the infrastructure suite. Two advanced scenarios
timed out waiting for the composer to become enabled; a third timed out waiting for
a summary turn to finish. The original 12-second assertions were retained. The
captured trace showed successful local requests taking approximately 8.6–9.8 seconds.
After the infrastructure suite finished and its containers stopped, all three failed
scenarios passed in a targeted rerun with no application, timeout or assertion
changes. This is a complete set of twelve passing scenarios across those runs,
not a claim that the initial full run passed. Original failure evidence was retained
outside Git. Initial development checks also found import-order/formatting issues,
which were corrected before the recorded final checks.

The new browser scenario verifies all seven weekdays, closed weekends, read refresh,
no editing/confirmation controls and no conversation creation. Every observed API
request in that scenario is GET. Component tests cover split shifts, date overrides,
loading, null schedules, read failures and hiding stale values after failed refresh.
HTTP-mocked tests cover endpoint version, normalization, malformed responses and
missing fields, owner/mode/default identity checks and no fallback hours. The route
integration tests cover browser membership, null/error responses, identifier
allowlisting, no write methods and unchanged session/message/task/action counts.

Actual synthetic Mock screenshot, visually inspected:

![Read-only weekly working hours](../delivery/images/working-hours.png)


No .env change, paid inference, real scheduling call, real event-type mutation,
schedule write, meeting mutation, trace upload, commit or push is performed. Tests
use HTTP mocks or isolated Mock services, never owner databases. Existing normal
owner services are not rebuilt or restarted by this implementation task. No migration,
frozen-history change or dependency change is required. Historical image hashes and
release evidence predate this change and do not certify the updated source.

Cleanup completed: only the dedicated integration and isolated acceptance containers
were stopped, without removing persistent volumes. Normal owner services were left
running.

See [architecture and read boundaries](../architecture/working-hours.md).

## Later owner-authorized deployment, 2026-11-29

The owner subsequently authorized rebuilding and restarting the normal frontend and
backend to deploy View working hours. Both replacement services are healthy. The
74 packaged backend source/configuration hashes and served frontend assets match
current source and the local production build. Local health endpoints return 200.

The complete existing runtime configuration and Live mode were preserved. The .env
file retained identical content and metadata and remains ignored, untracked and
unstaged. PostgreSQL/Redis container identities and volume mounts are unchanged.
Normal startup retained migration 0003, with no new migration required. All five
application tables retained identical row counts and content digests across restart;
private rows and digests are not published.

Verification used only local health/configuration endpoints, static assets and
read-only database checks. No real schedule read or write, event-type operation,
booking operation, model request, commit or push was performed. The application is
available at http://localhost:3000. Actual real-account schedule permissions and
returned hours remain unverified by this deployment; the owner can open the new
read-only view to retrieve them.
