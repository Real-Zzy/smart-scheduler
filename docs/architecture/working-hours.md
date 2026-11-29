# Read-only Working Hours

## Scope and presentation

The owner authorized viewing working hours without editing them in CalPilot.
View working hours opens a read-only dialog from the agenda sidebar, including before
any conversation exists. It displays the authenticated account's default Cal.com
schedule name, schedule timezone, all seven weekdays, multiple daily intervals,
unavailable days and returned date overrides. Hours are local wall times in the
schedule's own timezone; replacing underscores is display-only.

The view does not claim that every event type uses the default schedule, or that
working hours are verified available slots. Event-specific schedules, date overrides,
calendar conflicts and booking rules can further restrict availability. Daily summary
statistics and ranking retain their existing server working-window configuration;
this scoped view does not silently change those calculations.

## Read boundary

GET /api/v1/working-hours uses the existing Host/Origin and opaque browser workspace
guards. It selects Resources.scheduling.for_workspace(...).for_session(...), then a
read-only WorkingHoursService. A fresh profile and default schedule establish owner
and mode identity. A nondefault schedule, foreign owner or different mode is rejected.
No client-supplied account or schedule identifier is accepted. Responses include only
name, timezone, expanded weekdays and date overrides, without owner or schedule IDs.
The route is no-store and has no write operations or conversation/action creation.

CalClient adds one finite GET operation: /v2/schedules/default, version 2024-06-11.
Typed external schemas allowlist required fields, validate timezone and local times,
and ignore unrelated external fields. The domain rejects reversed/empty weekly
intervals and invalid weekdays. An unavailable midnight override becomes an empty
period list. Explicit null means no default schedule; missing/malformed fields and
provider failures never become fabricated 09:00–17:00 hours. Existing bounded GET
retry policy applies. No schedule write endpoint or arbitrary resource URL is added.

Mock Mode returns synthetic Monday–Friday 09:00–17:00 UTC, matching its existing
synthetic slot-generation window, with weekends unavailable. It uses no HTTP, adds no
new Redis namespace and does not mutate Mock bookings or event types. The frontend
requests hours only while the dialog is mounted, offers explicit refresh and hides
previously loaded values when refresh fails. No LLM inference or paid model call is
needed. There is no migration, dependency change, user-preferences store or new Agent.

## Evidence boundary

The provider contract is based on the official
[default schedule documentation](https://cal.com/docs/api-reference/v2/schedules/get-default-schedule),
reviewed 2026-11-29, and tested with HTTP-mocked responses. OAuth usage requires
SCHEDULE_READ. No real account schedule read or write has been executed for this
extension. Actual local check results are recorded in the
[verification report](../development/working-hours-report.md).
