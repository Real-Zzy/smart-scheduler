# Read-only Empty-Slot Diagnostics

## Authorized scope

After book/reschedule returns no usable slots, the shared conversation workflow runs
bounded read-only checks and returns clarification without preparing an action.
Nonempty slot flows, cancellation and the existing approval/claim/fresh dispatch
validation remain unchanged. Diagnosis never authorizes a booking or overrides the
provider's empty result. No new Agent, LLM intent, migration or dependency is added.

## Evidence and actual schedule binding

A finite GET /v2/schedules/{id}, version 2024-06-11, extends CalClient. The provider
reads the selected event type through the existing fresh detail endpoint. Its
explicit scheduleId selects a specific schedule; explicit null selects the default.
An omitted binding, unsupported/nonordinary event type, wrong event/schedule identity,
foreign owner or unavailable/malformed schedule remains unverified. An event-specific
schedule never silently falls back to default hours. The diagnostic service verifies
fresh account ownership and mode, independently of the read-only default-hours panel.
No new schedule or event-type write port is introduced.

The schedule's timezone and date overrides define local working periods. Overrides
replace weekly rules, including unavailable dates. Periods are converted to UTC,
clipped to the requested window and merged across adjacent intervals, including
midnight. DST-ambiguous/nonexistent boundaries remain unverified rather than guessed.
The service checks whether a full requested duration fits continuously in the window's
working periods. A short window that is entirely inside working hours is not mislabeled
as outside hours. Working-hour descriptions are bounded to the first seven dates.

The three evidence categories are:

- Window too short: elapsed requested-window duration is shorter than the meeting.
- Outside working hours: no sufficiently long continuous working period fits the
  requested interval under the verified event-specific schedule.
- Existing booking overlap: actual accepted, pending or awaiting-host owner bookings
  overlap the window. Cancelled, rejected and superseded originals are excluded;
  rescheduling also excludes the exact current original booking UID.

All verified categories are reported together. Overlap in a broad search window is
explicitly described as overlap with part of that window, not proof that every start
is blocked. At most three booking intervals are displayed, followed by any additional
count; no booking/account/schedule IDs, attendee names or emails are included.

## Limits, privacy and safety

The diagnostic checks schedule evidence and booking evidence independently, each
under an eight-second deadline. Booking listing is limited to three existing bounded
pages and does not forward provider date filters that can omit overlapping records.
Positive overlaps in partial results remain evidence; incomplete/failed reads never
establish an absence of conflicts. Failure in one check retains other verified findings.
If no blocker is verified, the response explicitly states that the exact reason is
unknown. Default summary hours never substitute for missing provider evidence.

Cal.com empty slots do not identify every provider rule. The app does not read a
complete external calendar or prove attendee availability. Working-hour and booking
reads are sequential snapshots, not an atomic explanation of the provider's earlier
response. Extra calendar conflicts or rules can remain unknown even when a concrete
constraint is verified. An empty result with no identified blocker never authorizes
a write, even if these local checks appear to pass.

Only the generic diagnose_availability tool name, count, completeness and timing
enter allowlisted progress/observability. Private diagnostic text is normal scoped
conversation output, not trace metadata. The same shared graph publishes it to CLI,
REST/SSE and durable history. No paid inference or trace export is needed for diagnosis.
Mock uses the same service and its existing synthetic UTC weekday schedule.

## Contract sources

Official documentation reviewed 2026-11-29:

- [Get an event type](https://cal.com/docs/api-reference/v2/event-types/get-an-event-type).
- [Get a schedule](https://cal.com/docs/api-reference/v2/schedules/get-a-schedule).
- [Get default schedule](https://cal.com/docs/api-reference/v2/schedules/get-default-schedule).
- [Get available slots](https://cal.com/docs/api-reference/v2/slots/get-available-time-slots-for-an-event-type).

These are documentation-derived and HTTP-mocked contracts. No real provider read or
write was executed for this extension. See the
[local verification report](../development/availability-diagnostics-report.md).
