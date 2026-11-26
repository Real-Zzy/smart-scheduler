# Cal.com API Verification Report

Verification date: **2026-11-25 (America/New_York)**. Documentation was inspected
using the available web tool. Local shell DNS initially could not resolve cal.com;
documentation browsing worked. No `.env` existed and CAL_API_KEY was unavailable.
No credentials, private attendee information or raw account responses are recorded.

Statuses: DOCUMENTED means official documentation inspected; VERIFIED means an
account request succeeded and its response passed smoke validation; FAILED means
an attempted check failed; BLOCKED means a prerequisite prevented the request;
NOT_TESTED means it was deliberately not executed. Documentation and account
status are separate columns so documentation review cannot imply live success.

| Endpoint | Method | Documented version | Documentation status | Account status | Actual HTTP status | Sanitized observation / next action |
| --- | --- | --- | --- | --- | --- | --- |
| /v2/me | GET | None specified | DOCUMENTED | BLOCKED | Not sent | Supply owner API key, run verifier |
| /v2/event-types | GET | 2026-06-12 | DOCUMENTED | BLOCKED | Not sent | Supply key; configure usable event type |
| /v2/bookings | GET | 2026-05-01 | DOCUMENTED | BLOCKED | Not sent | Supply key; empty list is valid |
| /v2/slots | GET | 2024-09-04 | DOCUMENTED | BLOCKED | Not sent | Discover valid event type; never fabricate ID |
| /v2/bookings/{bookingUid} | GET | 2026-02-25 | DOCUMENTED | BLOCKED | Not sent | Supply key; use a returned UID if available |
| /v2/bookings | POST | 2026-02-25 | DOCUMENTED | NOT_TESTED | Not sent | Separate human-approved dedicated test workflow required |
| /v2/bookings/{bookingUid}/reschedule | POST | 2026-02-25 | DOCUMENTED | NOT_TESTED | Not sent | Separate approval and dedicated booking required |
| /v2/bookings/{bookingUid}/cancel | POST | 2026-02-25 | DOCUMENTED | NOT_TESTED | Not sent | Separate approval and dedicated booking required |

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

## Actual execution and remaining gates

`make verify-api` was executed without credentials: all five read checks were
BLOCKED, HTTP status absent, exit 2. See [exact local results](../development/phase0-report.md).
No account request and no mutation was sent. Unit tests use synthetic mocked
responses and do not change these account statuses.

Smallest next step: configure a valid owner API key locally, ensure an ordinary
test event type exists, then run `make verify-api`. Record sanitized statuses and
codes here. If there is no booking to retrieve, explicitly record NOT_TESTED;
creation is not implicitly authorized. Full Phase 0 account acceptance remains
BLOCKED until mandatory available account checks are satisfied.
