# Cal.com API Reference

## Evidence and authentication

Reviewed official API v2 docs on **2026-11-25** via the documentation browser.
Contracts here are documentation-derived; owner-reported account verification
was recorded on **2026-11-26** for profile, event types, an empty booking list and
slots. Owner-supplied final Phase 2 evidence additionally verifies the controlled
create/retrieve/reschedule/cancel lifecycle. This does not verify every documented
variant or error behavior. Numeric success codes in the contract table below are
documentation-derived, not observed mutation HTTP codes. See the
[verification report](cal-api-verification.md). Base URL: `https://api.cal.com/v2`.
Use HTTPS and server-only `Authorization: Bearer <CAL_API_KEY>`. Create a key under
Cal.com Settings > Security; restrict its access and lifetime where available.
OAuth is recommended by Cal.com for distributed integrations; this local challenge
uses the owner's API key. Do not add deprecated Platform infrastructure.

Sources: [documentation index](https://cal.com/docs/llms.txt) and
[API introduction](https://cal.com/docs/api-reference/v2/introduction).
The introduction describes authentication broadly; individual schemas expose
optional authentication on some public booking/event-type paths. CalPilot sends
the owner's credential for all account checks and does not rely on public access.

## Endpoint contracts

Versions below are independent, not a shared global default. No version header is
documented for `/me`; omit it rather than inventing one. GET endpoints have no
request body. Endpoint schemas generally document success responses without a
complete per-endpoint error schema; account-specific error bodies remain unverified.

| Method and path | cal-api-version | Inputs and authentication | Success shape and pagination | Official source |
| --- | --- | --- | --- | --- |
| GET /me | None documented | Bearer required; no query parameters. OAuth needs PROFILE_READ. | 200: status plus data object containing account ID, username, email and timezone; no pagination | [Profile](https://cal.com/docs/api-reference/v2/me/get-my-profile) |
| GET /event-types | 2026-06-12 | Bearer optional in schema; used for owner's private types. Optional username, eventSlug, usernames, orgSlug/orgId and sortCreatedAt. eventSlug requires username. | 200: status plus data array; IDs, slug, title, lengthInMinutes and booking rules. No pagination parameters in inspected schema. | [Event types](https://cal.com/docs/api-reference/v2/event-types/list-event-types) |
| GET /bookings | 2026-05-01 | Bearer required. All query parameters optional; one status, afterStart/beforeEnd, attendee filters, event type filters, sort fields, cursor and limit. | 200: status, data array, pagination with nextCursor and hasMore. limit defaults to 50, range 1–100. | [List](https://cal.com/docs/api-reference/v2/bookings/get-all-bookings) |
| GET /bookings/{bookingUid} | 2026-02-25 | Required path UID; Bearer optional in schema; authorized owner access used. | 200: status and booking object or recurring array; seated variants possible. No pagination. | [Retrieve](https://cal.com/docs/api-reference/v2/bookings/get-a-booking) |
| GET /slots | 2024-09-04 | Bearer shown as required. start and end required in UTC; specify actual eventTypeId, or documented slug/owner combination. Optional timeZone, format, duration and bookingUidToReschedule. | 200: status and data map from date to slot arrays; empty data object is valid. No cursor pagination. | [Slots](https://cal.com/docs/api-reference/v2/slots/get-available-time-slots-for-an-event-type) |
| POST /bookings | 2026-02-25 | Required start and attendee; eventTypeId or documented slug/owner alternative. Bearer optional in schema; CalPilot always uses owner credentials. | 201: status and booking data; recurring and seated variants. No pagination. | [Create](https://cal.com/docs/api-reference/v2/bookings/create-a-booking) |
| POST /bookings/{bookingUid}/cancel | 2026-02-25 | Required path UID and JSON body; normal booking body may be empty, cancellationReason optional. seatUid required for attendee seat cancellation. Bearer needed for host-wide seat cancellation. | 200: status and booking data or recurring array; no pagination. | [Cancel](https://cal.com/docs/api-reference/v2/bookings/cancel-a-booking) |
| POST /bookings/{bookingUid}/reschedule | 2026-02-25 | Required UID, JSON start; seated branch also seatUid. Optional reschedulingReason, rescheduledBy and lengthInMinutes. Bearer optional in schema; CalPilot uses owner credentials. | 201: status and resulting booking data; recurring/seated variants; no pagination. | [Reschedule](https://cal.com/docs/api-reference/v2/bookings/reschedule-a-booking) |

For standard creation, attendee contains name and IANA timeZone; supply email for
email-based event types, and phone details where event rules require them. Fetch
booking fields, location options, duration options and verification requirements
from the selected event type; do not treat the minimal request as universally
sufficient. Use `bookingFieldsResponses` for required custom fields. Optional
`guests` is a list of guest emails, not proof of universal multi-attendee support.
Phase 2 inspects nested attendee and event-type schemas before enabling writes.

## Representative structures

These deliberately reduced illustrative fragments are authored examples, not live
responses or complete validation schemas. Names and personal account data are
omitted; identifiers represent discovered values, never IDs to send as defaults.

```json
{
  "status": "success",
  "data": [],
  "pagination": {"nextCursor": null, "hasMore": false}
}
```

```json
{
  "status": "success",
  "data": {"2030-01-10": [{"start": "2030-01-10T14:00:00Z"}]}
}
```

Booking objects include `uid`, `id`, `status`, `start`, `end`, event type and
attendees. Profile and event-type response shapes are summarized in the table.
The utility validates only the subset necessary for a smoke check; it is not a
full production schema validator.

## Pagination, time and status semantics

List version 2026-05-01 uses `cursor`/`limit` and `pagination.nextCursor`/`hasMore`,
not offset pagination. Preserve filters between pages. A single status filter can
be upcoming, recurring, past, cancelled or unconfirmed; multiple statuses require
separate queries. These list categories differ from booking lifecycle status.
The smoke utility intentionally reads one page of ten bookings; production listing
must exhaust bounded pagination and distinguish partial results.

Booking status includes accepted, pending, cancelled, rejected and awaiting_host.
Rescheduling accepts accepted/pending bookings; cancelled/rejected/awaiting_host
are documented 400 cases. A pending reschedule can still need Cal.com host approval.
CalPilot confirmation does not replace that provider approval.

Use UTC ISO 8601 start/end parameters and explicit IANA display timezones.
Slots default to UTC unless `timeZone` is set; `format=range` returns start/end.
For rescheduling, include `bookingUidToReschedule` when searching availability.
Do not interpret a slot as a reservation or guaranteed successful mutation.

## Mutations and event restrictions

Ordinary cancellation may include a reason; recurring UIDs can affect multiple
recurrences. Seat-specific behavior differs, including per-recurrence constraints.
Default P0 support should be ordinary non-recurring, non-seated owned event types;
clarify or explicitly reject unsupported variants rather than expanding scope
silently. Reschedule through its endpoint and follow returned UID/linkage.
Hidden event types/fields are only returned for the owner; other callers see public
fields. Payment, custom location, host approval, email verification, minimum notice,
booking windows and calendar configuration can prevent a minimal booking request.

Never enable availability-bypass flags such as `allowConflicts`,
`allowBookingOutOfBounds` or `skipBookingLimits`. Mutations always need CalPilot
Action Controller authorization even when Cal.com accepts unauthenticated calls.
No dedicated mutation smoke workflow is implemented or executed in Phase 0.

## Errors, limits and retries

The introduction documents a default API-key allowance of 120 requests/minute;
account-specific increases are possible. Treat 429 as a rate limit and use a valid
Retry-After if present in future production read retry logic; its presence is not
verified. The Phase 0 verifier performs no retries at all.

Handle 400 validation/rule failures, 401 authentication, 403 permissions, 404
missing/stale target, 429 throttling and 5xx provider failures defensively.
Except for the reschedule 400 cases above, the inspected endpoint pages do not
fully enumerate these error contracts. Do not assume a universal error JSON shape;
normalize internally and never print raw bodies. Test mocked cases separately
from account experiments. Read retries may use bounded backoff in Phase 2.

External timeout after mutation dispatch is UNKNOWN; never automatically retry.
No provider idempotency guarantee was established from these endpoint pages.
Local PostgreSQL claims reduce duplicate dispatch but do not guarantee exactly-once
external effects. Reconcile before deciding whether another human-approved action
is safe. See [ADR 0006](../adr/0006-idempotency-and-reconciliation.md).

## Compatibility adjustments and follow-up

Use endpoint-specific versions, current event type `lengthInMinutes` fields and
cursor-based booking pagination. These are adapter-level adjustments within the
approved architecture, not changes to the stack. The earlier read runs verified
profile, event types, an empty booking list and slots. Owner-supplied final Phase 2
evidence closes detail and mutation lifecycle verification for an ordinary
30-minute booking. Broader permission behavior, other booking variants, empty-slot
causes and rate-limit headers remain unverified.

## Phase 2 implementation and contract recheck (2026-11-26)

All eight official method/path contracts were reconfirmed. Version mapping remains
unchanged. Booking inputs use eventTypeId, start, attendee and optional
lengthInMinutes/bookingFieldsResponses. Creation and rescheduling send
lengthInMinutes only for event types with lengthInMinutesOptions; a live
single-length event type returned HTTP 400 when it was sent. The adapter requests
slot format=range to validate both boundaries. Required event type custom field
slugs are distinguished from system field discriminators in the 2026-06-12 schema.
Hidden required fields such as the default title are filled by Cal.com, and name
and email come from the attendee, so neither blocks support. OwnerId is used for the
ordinary event ownership check. A missing profile timezone uses the validated
configuration fallback; missing identity never does.

The supported write subset is ordinary individual, non-recurring/non-seated event
types without payment, instant-meeting or email-code requirements. Supported
alternative durations and required scalar custom fields are validated. Required
unsupported system fields, group scheduling and unsupported variants are rejected
rather than guessed. Provider-side rules such as calendar configuration, booking
windows and field choices can still produce a normalized known rejection after
fresh availability. No availability-bypass flags are sent.

BookingService walks cursor pages with one status per request, a total page budget,
repeated-cursor protection, UID deduplication and deterministic ordering. It does
not forward afterStart/beforeEnd because those can exclude bookings overlapping a
requested half-open interval. It filters start < window.end and end > window.start
locally. Limits/errors after partial retrieval produce complete=false with an
explicit limitation. Upcoming/recurring/unconfirmed filters have documented
NOW-minus-one-hour anchors; arbitrary-window overlap with those filters is flagged
incomplete via provider_status_anchor. Omit status filters for a bounded all-status
walk when overlap completeness is required; reaching the page cap remains partial.

CalClient permits up to two retries for transient safe GET failures within a
30-second total budget, exponential jitter, explicit connection/read/write/pool
timeouts and supported Retry-After seconds/date handling. It never shortens a
Retry-After to fit the budget. Invalid/auth/permission/known non-transient failures
are not retried. Redirects and proxy environment inheritance are disabled. The
configured trusted HTTPS host and /v2 prefix are fixed; path UIDs are validated.

HTTP 400 remains a generic known InvalidRequest unless application validation
already establishes a conflict; the adapter does not infer conflict from unstable
message text or assume all conflicts are 409. Unknown 4xx failures remain distinct
ProviderRejected errors. Mutation timeouts, interruption, redirects, 408/5xx or malformed
success responses are UncertainMutation and become durable UNKNOWN. Raw provider
bodies, exception details and secrets are never retained in errors/logs.

Typed read responses were independently VERIFIED for profile, event types, an
empty booking list and slots. Owner-supplied terminal evidence now verifies the
ordinary live lifecycle, including nonempty detail parsing. All eight required
endpoint contracts have been exercised against the real provider across the
earlier reads and that lifecycle. Mutation HTTP codes were not supplied and must
not be inferred from documented success codes. See
[verification](cal-api-verification.md) and the
[Phase 2 report](../development/phase2-report.md).

## Experimentally verified rescheduling behavior

In the owner-approved live lifecycle, rescheduling returned a different UID:
original_booking_uid became replacement_booking_uid. Retrieval of the replacement
confirmed the expected new start/end, accepted status and a previous-UID relationship
to original_booking_uid. Subsequent cancellation targeted replacement_booking_uid,
and final retrieval confirmed cancelled status. These are owner-supplied actual
observations for this ordinary event, not a guarantee that every reschedule changes
UID or that every provider variant behaves identically.

Future conversational context must use the latest verified booking UID after
rescheduling for subsequent retrieval, cancellation or rescheduling. Preserve
previous-UID linkage for audit/history rather than continuing to target the old UID.
A malformed or unverifiable result remains uncertain under the existing policy;
never guess a replacement UID or automatically retry a write.

## Phase 6 additional guest contract

The official [create booking documentation](https://cal.com/docs/api-reference/v2/bookings/create-a-booking)
(version 2026-02-25) accepts a primary attendee and optional guests email array.
CalPilot sends that documented field for ordinary supported events, deduplicates
validated addresses and includes them in immutable approval previews. Returned
guest evidence must match; rescheduling must preserve it. Event-specific restrictions
are enforced by the provider, and guest calendars are not independently checked.
HTTP-mocked serialization and Mock lifecycle tests do not constitute live guest
verification. Updated live extraction and live multi-attendee booking are NOT_TESTED.


## Owner-authorized event type editing extension

GET /v2/event-types/{id} and PATCH /v2/event-types/{id} use cal-api-version 2026-06-12.
The first editor sends only title, description, lengthInMinutes and
lengthInMinutesOptions. The options must include the default. Ownership is read
from the explicit ownerId, not inferred merely from host membership. Only supported
ordinary individual, non-team and non-managed types are editable.

References: [get an event type](https://cal.com/docs/api-reference/v2/event-types/get-an-event-type)
and [update an event type](https://cal.com/docs/api-reference/v2/event-types/update-an-event-type),
reviewed 2026-11-29. The update documentation states that omitting bookingFields
retains existing fields and omitting allowAffectingUpcomingBookings refuses updates
that require that opt-in. These are documentation-derived contracts and HTTP-mocked
tests, not real-account write verification. The earlier eight required live endpoint
contracts remain historical; these two additional contracts have not been exercised
against the real provider. No new live mutation authorization is implied.


## Owner-authorized event type creation

POST /v2/event-types uses cal-api-version 2026-06-12. The ordinary individual creation
port sends only title, description, slug, lengthInMinutes and lengthInMinutesOptions.
It reads the actual returned ID using the existing detail endpoint to verify ownership
and settings. The implementation does not send team/recurrence/seats configuration or
automatically change booking fields, schedules or connected calendars. Provider defaults
remain subject to a fresh ordinary/supported-type validation.

Reference: [create an event type](https://cal.com/docs/api-reference/v2/event-types/create-an-event-type),
reviewed 2026-11-29. This is a documentation-derived contract and HTTP-mocked evidence;
no real creation request or creation permission verification was performed.

## Read-only working hours extension

GET /v2/schedules/default uses cal-api-version 2024-06-11 and returns the authenticated
user's default schedule or null. The adapter reads name, timeZone, availability and
overrides, with fresh profile ownership verification. Public working-hours views
omit account and schedule identifiers and do not imply actual slot availability.
No schedule creation, update or deletion endpoint is exposed.

Reference: [get default schedule](https://cal.com/docs/api-reference/v2/schedules/get-default-schedule),
reviewed 2026-11-29. OAuth tokens require SCHEDULE_READ. Local evidence is HTTP-mocked;
this new endpoint has not been exercised against the real account by this update.

## Empty-slot diagnosis extension

GET /v2/schedules/{scheduleId} uses cal-api-version 2024-06-11. The selected event's
fresh detail response establishes scheduleId; only explicit null selects the default
schedule. Missing binding, foreign ownership, mode/identity mismatch or failed reads
remain unverified. No schedule write route or mutation retry is added.

References: [get a schedule](https://cal.com/docs/api-reference/v2/schedules/get-a-schedule)
and [get an event type](https://cal.com/docs/api-reference/v2/event-types/get-an-event-type),
reviewed 2026-11-29. These additional read contracts are HTTP-mocked, not exercised
on the real account by this update. Slots remain authoritative for availability;
local diagnostic evidence does not explain every provider rule or permit booking.
