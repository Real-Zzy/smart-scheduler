# Cal.com API Verification Report

Documentation review date: **2026-11-25 (America/New_York)**.
Phase 0 acceptance and Phase 2 final documentation update:
**2026-11-26 (America/New_York)**. The owner configured a
valid API key in the ignored local `.env` and supplied the successful
`make verify-api` results below. The exact live-run timestamp and numeric exit code
were not supplied. These are owner-reported account results, not a new live run by
the documentation updater. No credentials, attendee information or raw account
responses are recorded. The previous missing-credential blocker is resolved.
The owner has since supplied successful live lifecycle evidence; the current
account status table includes that evidence. The documentation updater did not
rerun live scheduling mutations.

Statuses: DOCUMENTED means official documentation inspected; VERIFIED means an
account request succeeded and its response passed smoke validation; FAILED means
an attempted check failed; BLOCKED means a prerequisite prevented the request;
NOT_TESTED means it was deliberately not executed. Documentation and account
status are separate columns so documentation review cannot imply live success.

| Endpoint | Method | Documented version | Documentation status | Account status | Actual HTTP status | Sanitized observation / next action |
| --- | --- | --- | --- | --- | --- | --- |
| /v2/me | GET | Not specified | DOCUMENTED | VERIFIED | 200 | Owner-reported successful profile check |
| /v2/event-types | GET | 2026-06-12 | DOCUMENTED | VERIFIED | 200 | Owner-reported successful event type check |
| /v2/bookings | GET | 2026-05-01 | DOCUMENTED | VERIFIED | 200 | Valid empty result during the earlier read run |
| /v2/slots | GET | 2024-09-04 | DOCUMENTED | VERIFIED | 200 | Owner-reported successful availability check |
| /v2/bookings/{bookingUid} | GET | 2026-02-25 | DOCUMENTED | VERIFIED | Not supplied | Owner-run lifecycle retrieved created, replacement and final cancelled booking |
| /v2/bookings | POST | 2026-02-25 | DOCUMENTED | VERIFIED | Not supplied | Owner-run lifecycle; separate explicit human approval |
| /v2/bookings/{bookingUid}/reschedule | POST | 2026-02-25 | DOCUMENTED | VERIFIED | Not supplied | Owner-run lifecycle; separate explicit human approval |
| /v2/bookings/{bookingUid}/cancel | POST | 2026-02-25 | DOCUMENTED | VERIFIED | Not supplied | Owner-run lifecycle; separate explicit human approval |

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

The original utility has no mutation option. During Phase 0 this workflow was omitted
to keep Phase 0 safe and small. The separate Phase 2 lifecycle utility requires CLI opt-in, designated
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

The later owner-run Phase 2 lifecycle supplied actual booking detail evidence.
For any future independently authorized test, retrieve an actual booking UID
before testing detail retrieval.
Mutation verification requires a dedicated test booking, designated attendee and
event type, exact previews and separate explicit human approval for each mutation.
No mutation is authorized by this deferral. Never modify unrelated bookings or
retry an uncertain external write.

## Historical Phase 2 read-only production adapter verification (2026-11-26)

The updater safely reran `UV_CACHE_DIR=/private/tmp/calpilot-uv-cache make verify-api`:
exit 0, all four applicable account reads VERIFIED with HTTP 200, booking list
validly empty, booking detail NOT_TESTED due to no UID. The original verifier
remains GET-only and unchanged.

The new production LiveCalProvider was also exercised with GET-only calls using
a temporary `/private/tmp/calpilot-phase2-readonly.py` harness. Command:
`PYTHONPATH=backend UV_CACHE_DIR=/private/tmp/calpilot-uv-cache uv run --locked python
/private/tmp/calpilot-phase2-readonly.py`, exit 0. Credentials were loaded internally
from ignored configuration, not printed. A hook emitted only fixed endpoint labels,
versions and status codes; no attendee/account payloads were recorded.

| Production adapter operation | Version | HTTP | Status | Sanitized observation |
| --- | --- | --- | --- | --- |
| GET /v2/me | Not specified | 200 | VERIFIED | Typed account schema parsed |
| GET /v2/event-types | 2026-06-12 | 200 | VERIFIED | Typed event type schema parsed |
| GET /v2/bookings | 2026-05-01 | 200 | VERIFIED | Empty list and terminal cursor metadata parsed |
| GET /v2/slots | 2024-09-04 | 200 | VERIFIED | Nonempty range-format slots parsed for an actual event type |
| GET /v2/bookings/{bookingUid} | 2026-02-25 | N/A | NOT_TESTED | No booking UID exists |
| POST /v2/bookings | 2026-02-25 | N/A | NOT_TESTED | Awaiting owner-approved dedicated lifecycle |
| POST /v2/bookings/{bookingUid}/reschedule | 2026-02-25 | N/A | NOT_TESTED | Awaiting separate interactive approval |
| POST /v2/bookings/{bookingUid}/cancel | 2026-02-25 | N/A | NOT_TESTED | Awaiting separate interactive approval |

At that earlier read-only stage, the missing live lifecycle was a BLOCKED Phase 2
acceptance gate. The NOT_TESTED rows above are historical results of that GET-only
run; the final owner-supplied lifecycle below supersedes them for acceptance.

## Final Phase 2 owner-supplied live lifecycle evidence

Status: VERIFIED. Evidence source: the owner's supplied account of actual terminal
results from the existing controlled interactive utility, recorded in this update.
The exact execution timestamp and mutation HTTP status codes were not supplied.
This is separate from the updater's independently executed local quality and
PostgreSQL/Redis checks. No live API calls were rerun for this documentation update.

1. Actual available slots were retrieved for the dedicated 30-minute test.
2. Creation used an independent action identity and explicit human terminal approval.
   original_booking_uid was retrieved with accepted status, scheduled for
   November 30, 2026, 13:00–13:30 EST (18:00–18:30 UTC).
3. A subsequent availability query excluded the newly occupied slot.
4. Rescheduling used a second independent action identity and separate approval.
   It returned replacement_booking_uid, different from original_booking_uid.
5. Retrieval of replacement_booking_uid confirmed November 30, 2026,
   14:00–14:30 EST (19:00–19:30 UTC), accepted status and a previous-UID
   relationship to original_booking_uid.
6. Cancellation targeted replacement_booking_uid after a third independent action
   identity and explicit approval. Final retrieval confirmed cancelled status.
7. The utility returned the following sanitized final result:

```json
{
  "status": "VERIFIED",
  "final_booking_status": "cancelled"
}
```

All eight required Cal.com endpoint contracts have now been exercised against the
real provider across the previous read tests and completed owner-run lifecycle.
No numeric mutation HTTP status is inferred. Evidence covers this ordinary test
lifecycle, not every event variant, error condition or permission scope. No real
attendee/account/event/action identifiers, booking UIDs, hashes or terminal
previews are retained here. Sanitized UID labels explain the observed relationship.

Future conversational context must adopt the latest verified booking UID after
rescheduling; retain the previous UID as history. The final test booking is
verified cancelled; this update performs no cleanup or additional mutations.
The prior live gate is resolved. See the
[Phase 2 acceptance report](../development/phase2-report.md) for local checks and
Phase 3 readiness. Selected-user-timezone slot display and an explicit structured
rescheduling success event are minor future presentation improvements.


## Event type editor extension, 2026-11-29

The later owner-authorized editor adds event-type detail GET and update PATCH
contracts. These have HTTP-mocked and isolated Mock verification only; neither was
executed against the real provider in this update. The historical eight-contract
live record above does not verify these additions. No actual event type or real
booking was created, modified, rescheduled or cancelled during editor development.
See [editor verification](../development/event-type-editing-report.md).


## Event type creation extension, 2026-11-29

The new POST event-types contract has HTTP-mocked and isolated Mock verification
only. No real event type was created and no real meeting was operated on. The earlier
eight-contract live lifecycle record does not verify this additional contract or
the owner's creation permission. See [creation verification](../development/event-type-creation-report.md).
