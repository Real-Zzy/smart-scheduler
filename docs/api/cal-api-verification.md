# Cal.com API Verification Report

Documentation review date: **2026-11-25 (America/New_York)**.
Final acceptance update: **2026-11-26 (America/New_York)**. The owner configured a
valid API key in the ignored local `.env` and supplied the successful
`make verify-api` results below. The exact live-run timestamp and numeric exit code
were not supplied. These are owner-reported account results, not a new live run by
the documentation updater. No credentials, attendee information or raw account
responses are recorded. The previous missing-credential blocker is resolved.

Statuses: DOCUMENTED means official documentation inspected; VERIFIED means an
account request succeeded and its response passed smoke validation; FAILED means
an attempted check failed; BLOCKED means a prerequisite prevented the request;
NOT_TESTED means it was deliberately not executed. Documentation and account
status are separate columns so documentation review cannot imply live success.

| Endpoint | Method | Documented version | Documentation status | Account status | Actual HTTP status | Sanitized observation / next action |
| --- | --- | --- | --- | --- | --- | --- |
| /v2/me | GET | Not specified | DOCUMENTED | VERIFIED | 200 | Owner-reported successful profile check |
| /v2/event-types | GET | 2026-06-12 | DOCUMENTED | VERIFIED | 200 | Owner-reported successful event type check |
| /v2/bookings | GET | 2026-05-01 | DOCUMENTED | VERIFIED | 200 | Valid empty result; account currently contains no bookings |
| /v2/slots | GET | 2024-09-04 | DOCUMENTED | VERIFIED | 200 | Owner-reported successful availability check |
| /v2/bookings/{bookingUid} | GET | 2026-02-25 | DOCUMENTED | NOT_TESTED | N/A | No booking UID available; deferred to Phase 2 |
| /v2/bookings | POST | 2026-02-25 | DOCUMENTED | NOT_TESTED | N/A | Deferred to Phase 2; dedicated test booking and explicit approval required |
| /v2/bookings/{bookingUid}/reschedule | POST | 2026-02-25 | DOCUMENTED | NOT_TESTED | N/A | Deferred to Phase 2; dedicated test booking and explicit approval required |
| /v2/bookings/{bookingUid}/cancel | POST | 2026-02-25 | DOCUMENTED | NOT_TESTED | N/A | Deferred to Phase 2; dedicated test booking and explicit approval required |

Official endpoint links and request/response details are in the
[API reference](cal-api-reference.md). Method, path, authentication, version,
inputs, success schema and pagination were inspected independently. Error schemas
are incomplete in the official endpoint pages; this limitation is documented,
not filled with invented per-endpoint guarantees.

## Read-only utility

Run `make verify-api` after supplying CAL_API_KEY via environment or an ignored
root `.env`. Existing environment takes precedence. Use `--env-file` to select an
ignored local file. A custom base URL is an explicit operator trust decision:
credentials are sent there, so use only a trusted HTTPS Cal.com installation.
Redirects and environment proxies are disabled. The utility fetches profile, event
types, a bounded booking page, slots from a discovered ID, and a booking detail
when a UID is discovered. Empty slots/bookings are valid; an unavailable detail
UID is NOT_TESTED, while no usable event type blocks the mandatory slot check.

Output contains only fixed endpoint names, pinned versions, statuses, HTTP codes
and allowlisted observations. It excludes IDs, payloads, response bodies, attendee
fields, URLs containing identifiers, headers and exception details. Exit codes:
0 = applicable checks succeeded (detail may be NOT_TESTED on an empty account);
1 = at least one FAILED check; 2 = blocked prerequisite/configuration. This command
is a deliberate live diagnostic even though future application mode defaults to mock.

The utility has no mutation option. This optional workflow was intentionally omitted
to keep Phase 0 safe and small. If added later, it must require CLI opt-in, designated
test attendee/event type, exact previews and interactive approval before every
create/reschedule/cancel. Never use unrelated bookings or retry uncertain writes.
Report any test booking that cannot be cleaned up and require manual intervention.

## Actual execution and Phase 0 acceptance

The initial 2026-11-25 run returned exit 2 because credentials were unavailable.
That historical result is superseded by the successful owner-reported read-only
run recorded above. No new live run or scheduling mutation was performed during
this documentation update. Mocked unit tests remain separate from account evidence.

All applicable Phase 0 account reads passed: profile, event types, booking list and
slots returned HTTP 200 and VERIFIED. The valid empty booking list leaves no UID
for booking-detail retrieval. The owner explicitly deferred that check and all
live create/reschedule/cancel verification to Phase 2; these NOT_TESTED items do
not block Phase 0 acceptance. See the [final report](../development/phase0-report.md)
for repository quality results and the acceptance decision.

Phase 2 must retrieve an actual booking UID before testing detail retrieval.
Mutation verification requires a dedicated test booking, designated attendee and
event type, exact previews and separate explicit human approval for each mutation.
No mutation is authorized by this deferral. Never modify unrelated bookings or
retry an uncertain external write.
