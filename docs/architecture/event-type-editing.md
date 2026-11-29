# Owned Event Type Editing

## Authorized extension

The owner authorized this addition after Phase 8 acceptance feedback. It extends the
same modular monolith, single shared conversation service and durable Action Controller.
It is not a second agent, scheduling mirror or unrestricted configuration API.

The first version edits only the name, description, default duration and allowed
durations of explicitly owned ordinary individual event types. A missing owner,
foreign owner, managed parent, team, unsupported scheduling mode or unsupported type
fails closed. Names are bounded at 200 characters, descriptions at 5000, and up to
20 distinct integer duration choices at 1–1440 minutes must include the default.
Empty descriptions can be explicitly saved; empty names and invalid choices cannot.

## Browser flow and shared authorization

1. Event types opens a workspace/session-scoped, read-only catalog of editable types.
2. The form submits a typed edit draft through the existing chat stream. Preparing
   the draft performs fresh ownership and type checks, then stores the immutable
   request, original snapshot, account identity, mode, session, action and expiry.
3. A before/after table displays all four settings, including unchanged settings and
   explicit empty descriptions. The shared graph saves before its approval interrupt.
4. Only a separate whole user confirmation or bound approval button can resume the
   existing confirmation/claim path. Booking-specific or cancellation-specific text
   does not authorize an event-type edit. A repeated preview retains action identity;
   only the latest matching message has controls.
5. The executor commits its exclusive claim, re-reads ownership and the original
   snapshot, and records fenced dispatch intent before one PATCH. Stale settings,
   expired approval, a different owner or unsupported type prevent dispatch.
6. A successful response is checked and settings are retrieved again through a fresh
   detail read. Only matching verified settings yield SUCCEEDED. No booking endpoint
   is invoked. Existing Mock bookings and their verified latest UID remain unchanged.

An edit draft cannot replace an active approval or active task plan. Preparing a valid
edit starts a separate operation in the current conversation and replaces an incomplete
single scheduling draft without a pending action; retry that booking request afterward.
An invalid edit leaves the prior draft intact. Rejected edits do not save settings.

HTTP retains existing Host/Origin, opaque browser context, CSRF and session-membership
checks. The catalog returns only the ID and editable settings, not account IDs or
credentials. Draft fields are part of request-identity comparison, so reusing a request
UUID with a different edit is rejected. A structured draft never constitutes consent.

## Provider contracts and cache behavior

The finite CalClient adds GET and PATCH event-types/{id}, both with API version
2026-06-12. PATCH sends only title, description, lengthInMinutes and
lengthInMinutesOptions; no booking fields, locations, seats or confirmation settings
are overwritten. Cal.com documents that omission of allowAffectingUpcomingBookings
refuses updates requiring that opt-in. No live edit or booking-effect verification
has been performed for this extension.

Event matching reads the current catalog rather than a stale cached snapshot, so
saved durations become eligible in later conversations. Execution still validates
fresh event constraints and availability independently. Browser catalog queries are
invalidated after verified writes. Mock overrides use the existing Redis scheduler
state and atomic compare-and-set, sharing only an explicit workspace namespace;
other workspaces and CLI session namespaces remain isolated.

The provider does not supply an implemented compare-and-swap condition for an edit.
Fresh snapshot validation detects earlier changes; it is not a guarantee against an
external edit racing after that read. Local authorization and idempotency do not
establish exactly-once external execution.

## Failure and recovery

Timeouts, ambiguous PATCH responses, mismatched results or failed verification reads
remain UNKNOWN after dispatch. No automatic write retry, cleanup or rollback occurs.
The existing stale-executor fences and turn-publication leases apply. Configuration
UNKNOWN actions require manual review; booking reconciliation never casts an event
snapshot as a booking or dispatches a replacement edit. New writes in that conversation
remain blocked while an outcome is unresolved. Lost pending checkpoints recover the
same before/after preview and require a fresh explicit confirmation.

Migration 0002 widens the existing task/action vocabulary and check constraints;
revision 0001 and its transition trigger are unchanged. No new table or dependency is
introduced. Downgrade refuses while edit history exists, preserving audit records.
Apply migrations only through the existing advisory-locked startup or migration flow.

## Unsupported-duration guidance

If no compatible type supports the requested duration, the response explains why,
lists the currently supported catalog titles and all allowed durations, and marks
those alternatives as not meeting the requested duration. It offers configuration
through Cal.com or the editor, or an explicitly different requested duration. It
never silently shortens the meeting. An empty or unsupported-only catalog is stated
explicitly. When a matching choice exists, only compatible requested-duration choices
are offered for disambiguation.
