# Owned Ordinary Event Type Creation

## Authorized scope

The owner authorized a New event type entry in the existing panel. The first version
accepts name, description, slug, default duration and allowed durations. It reuses
EventTypeSettings validation and adds a conservative slug policy: 1–100 lowercase
ASCII letters/numbers separated by single hyphens. The UI suggests a slug from the
name, preserves a manually edited slug and includes it in the confirmation preview.
The owner subsequently authorized a simplified creation form. Its basic fields are
Title, Booking URL (an automatically suggested but editable suffix) and Duration in
minutes. Advanced settings is initially collapsed and contains optional Description
and an Allow multiple durations switch. With the switch off, the draft derives its
only allowed duration from Duration. With it on, explicit allowed durations must
include Duration as the default. Collapsing the section retains entered values;
disabling multiple durations excludes the retained options from the submitted draft.
The existing editor retains its four-field behavior. Full previews still include all
five creation settings and require the unchanged separate explicit confirmation.

User names/descriptions retain their original language. A non-ASCII name may require
an explicitly supplied ASCII slug; no paid translation or inference is invoked.

Migration 0003 adds create_event_type to the existing task/action vocabulary and
widens its columns to 17 characters. Revisions 0001 and 0002, existing records,
transition guards, dependency locks and the five-table design remain unchanged.
Downgrade refuses while creation history exists, including rejected proposals.

## Preparation and independent confirmation

A typed event_type_create draft goes through Resources.conversation, the normal
turn-admission/publication fences and the existing approval-only graph entry. A turn
cannot contain both edit and creation drafts. Draft fields are included in request
identity checks. A draft never authorizes execution, including when its text contains
an approval word. Current approvals, active plans and unresolved outcomes cannot be
replaced by a new creation proposal.

Preparation reads the actual account and current catalog and rejects a known owned
slug collision. It persists the exact five settings, account, session, mode, immutable
hash, action identity and expiration. The full preview shows empty descriptions
explicitly and states that no meeting is booked. Only a separate explicit whole user
confirmation or bound button can resume the existing confirmation/claim path.
Booking/cancellation-specific consent cannot authorize type creation. A lost checkpoint
restores the same preview and requires confirmation again. Rejection and expiration
never create a type.

After the committed exclusive execution claim, the account and slug constraint are
checked again. A committed dispatch-intent row fences stale workers before one POST.
The returned type must be ordinary, supported, explicitly owned and match the approved
settings/slug. Its actual returned ID is saved as a receipt before a separate fresh
detail read verifies the created resource. Success publishes only safe configuration
fields, not account identifiers. Later booking requires its own availability checks
and independent approval; type creation never automatically resumes a booking write.

## Failure boundaries

Catalog checks cannot lock a remote namespace. A conflicting remote create can still
be rejected by the provider, without automatic slug changes or write retries. Timeouts,
malformed/mismatched responses and failed verification reads retain UNKNOWN. An actual
response ID receipt is preserved when available; a matching title/slug in a later list
is not adopted as proof of this action. Configuration reconciliation requires manual
review and never casts the resource as a booking, retries creation or cleans it up.
Local idempotency is not an exactly-once external execution guarantee.

Mock creation allocates a distinct positive ID using atomic compare-and-set in the
existing scheduler state. The event counter is separate from booking UID allocation.
New types appear in the catalog and are editable through the existing editor, without
modifying existing types or bookings. Shared browser workspace state stays isolated
from other workspaces and legacy CLI session namespaces.

## Counted panel entry

The sidebar entry reads view N event type or view N event types, with zero using the
plural. Both it and Generate Daily Summary fill the same sidebar action width. The
count is the complete catalog returned by the configured provider, including types
not eligible for editing; it is not the editable dropdown length. It is refreshed
on panel open, normal query refocus and verified mutations. Initial loading uses an
ellipsis; failures do not invent a zero or present a stale count as current.

GET /event-types/summary uses the existing browser workspace guard and returns only
the integer count. The scoped editable catalog remains GET /event-types?session_id=...
with session ownership checks. There is no unrestricted public write route, client
boolean consent, new agent, scheduling mirror or dependency.
