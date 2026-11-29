# Advanced Agent Features

## Implemented boundaries

Phase 6 extends the shared ConversationService with bounded sequential task plans,
DailyScheduleSummaryService, SlotRankingService and primary-attendee/additional-guest
contracts. It does not add an Agent, queue, database, custom checkpointer or booking
mirror. The root Python and frontend dependency lockfiles and migration 0001 are
preserved. No new schema is needed: the current conversation task holds its active
plan and each ordered logical task has an existing Task row. Historical completed
plans remain in durable message snapshots and child task records.

## Extraction and deterministic validation

```mermaid
flowchart LR
    U[Actual user request] --> L[Existing typed language provider]
    L --> P[Untrusted indexed task proposals]
    P --> V[Validate intents limits and earlier dependencies]
    V --> D[Server assigns plan and task identities]
    V --> C[Clarify unsupported decomposition without discarding tasks]
```

TaskProposal has intent, description, typed parameters, at most one zero-based
reference to an earlier task and optional use_freed_time. No model-generated trusted
IDs, authorization flags or outcome fields exist. MAX_PLAN_TASKS defaults to five
and is bounded to ten. Forward, self, cyclic, invalid and unresolved references are
rejected before persistence. This is an ordered bounded plan, not a general DAG.

Mock examples include:

- Show my schedule today and tomorrow.
- List tomorrow's meetings, then book a 30 minute meeting with Alex.
- Cancel my meeting with Alex and book a 30 minute meeting with Sarah, sarah@example.com at the freed-up time.
- Move my interview to Friday morning and show my updated Friday schedule.
- Book meetings with Alex and Sarah tomorrow afternoon.
- For task 2, email sarah@example.com.

Missing details belong to the active task. Explicit later-task updates merge only
into that task, and completed/uncertain tasks cannot be edited. Modifying a current
pending payload uses the existing supersession and fresh-preview path. The Mock
provider is a documented English phrase subset, not general semantic accuracy.
Updated OpenAI extraction recognizes the same finite proposal/summary/preference/
guest contracts; actual new-schema live compatibility remains NOT_TESTED.

## Sequential execution and dependencies

```mermaid
flowchart TD
    P[Persist validated plan and child tasks] --> N[Select next eligible task]
    N --> D{Dependencies verified?}
    D -->|No| B[Block task and retain prior outcomes]
    D -->|Yes| W[Reuse existing single-intent LangGraph workflow]
    W --> R[Persist actual result and task status]
    R --> N
```

PlanCoordinator runs inside ConversationService, not as a separate Agent. It reuses
existing single-intent graphs and stops at clarification or approval. Planned task
states are pending, executing, waiting_information, waiting_approval, succeeded,
failed, rejected, blocked, unknown and skipped. Plan states are ready, executing,
waiting_information, waiting_approval, completed, partial_failure and unknown.
Approval requirements come from trusted intent classification, never model consent.
Existing coarse TaskStatus/Intent columns are reused; detailed typed state is in
structured task metadata, and summary tasks map to the existing read intent.

The cancellation/freed-time scenario retains the actual verified prior booking
snapshot, verifies cancellation and queries fresh availability before preparing a
separate booking. Cancellation alone does not establish bookability. A conflict
asks for another time; it does not choose and execute a replacement automatically.
Rescheduled results preserve latest verified replacement UID context. Read tasks
query actual provider state after successful prerequisites. Failed prerequisites
block dependents; unrelated reads can still produce grounded results. No successful
operation is silently undone and no compensation write is automatic.

## Per-mutation approval

```mermaid
sequenceDiagram
    participant U as Actual user
    participant P as Plan coordinator
    participant G as Existing workflow
    participant A as Existing action controller
    P->>G: Prepare first eligible mutation
    G-->>U: Exact immutable preview
    U->>A: Independent explicit approval
    A-->>P: Durable verified result or UNKNOWN
    P->>G: Prepare next eligible mutation with neutral internal input
    G-->>U: Separate preview and fresh approval required
```

Each prepared action has its own immutable identity, expiry, approval and atomic
PostgreSQL execution claim. The coordinator clears any parent button event before
an internal step; neutral internal input cannot approve. User confirmation is never
transformed from a targeted-task prefix into whole-input consent. Text and browser
buttons still use ConfirmationService. An overall plan acknowledgement grants no
mutation authorization. A task's scoped graph/preparation UUID derives from its
server task identity and the actual durable user request identity, avoiding
collisions when one read/approval turn prepares the next task.

## Interruption and recovery

```mermaid
flowchart TD
    I[Interrupted task or browser reload] --> P[Load authoritative PostgreSQL plan]
    P --> A{Related action evidence}
    A -->|Pending| V[Restore exact preview and fresh approval gate]
    A -->|Terminal| R[Reuse durable result without dispatch]
    A -->|Uncertain| U[UNKNOWN and read-only reconciliation]
    U --> D{Verified desired state?}
    D -->|Yes| N[Revalidate and prepare eligible dependent task]
    D -->|No| B[Keep dependents blocked]
```

Plan creation and child references commit together. Plan/context publication and
child-state updates require the existing TurnLease. Plan-aware message metadata
identifies scoped orphan preparations; recovery finds their actual action rather
than inserting another. Stale workers cannot publish or prepare after retirement.
Missing checkpoints still require redisplayed exact details and a fresh actual
approval. Only verified durable action outcomes complete write tasks; generic help,
errors or restored metadata cannot be treated as successful mutation evidence.

UNKNOWN is never a retry permission. The ordinary read-only reconcile path refreshes
plan facts from authoritative actions. Completed writes are not replayed after
restart, reload or duplicate request. There is no cross-system exactly-once claim.
DB transactions remain short and never span inference, provider IO or human input.

## Deterministic daily briefing

```mermaid
flowchart LR
    D[Selected local day and working window] --> B[Bounded actual BookingService result]
    B --> F[Filter cancelled rejected and superseded records]
    F --> C[Clip intervals to real UTC day boundaries]
    C --> M[Merge occupied intervals and detect intersections]
    M --> S[Counts durations working occupancy and unallocated intervals]
    S --> P[Typed summary with completeness and limitations]
```

Use Summarize my schedule today, Give me my daily briefing, How busy am I tomorrow,
or How much meeting time do I have today. WORKING_START_HOUR/WORKING_END_HOUR default
to 09:00–17:00 local time; these are server settings, not persistent user profiles.

Relevant records overlap the selected local day. Accepted, pending and awaiting-host
bookings count conservatively as occupied; cancelled, rejected and superseded
replacement originals do not. Scheduled minutes sum day-clipped durations, while
occupied minutes merge overlapping/adjacent intervals. Overlap intervals require
strict intersection, so adjacency is not a conflict. Working occupancy is the union
clipped to the working window. Unallocated intervals are its complement and the
longest interval is calculated from those exact endpoints. Counts distinguish
completed from upcoming/in-progress using actual end times; pending count is separate.
UTC elapsed arithmetic respects 23/25-hour DST days, midnight crossings and meetings
outside working hours.

Partial provider data stays partial: counts/occupied duration are lower bounds,
missing conflicts cannot establish zero conflicts, and apparent unallocated
intervals are provisional. Known Cal.com bookings do not represent every external
calendar event. Unallocated time is never described as verified availability.
The agenda's Daily briefing button uses the same shared conversation workflow.

## Explainable slot ranking

```mermaid
flowchart LR
    P[Actual provider availability] --> H[Existing duration date mode and future filters]
    H --> X{Exact requested available time?}
    X -->|Yes| E[Preserve exact selection]
    X -->|Flexible| S[Score applicable known factors]
    S --> T[Stable descending score then chronological tie break]
    T --> U[Up to three recommendations with reasons]
    U --> A[User selects then separately approves]
```

Only AvailabilityService-returned slots are ranked. Hard time/date, duration, event
and rescheduling constraints are applied first. Exact available times are not
replaced by ranking. A flexible preferably morning/afternoon preference is separate
from a hard requested window; chronological requests retain chronological ordering.

Default heuristic weights are preference 0.40, meeting buffer 0.25, fragmentation
0.20 and earlier time 0.15. Each applicable factor lies in [0,1]. Total score is the
weighted sum divided by the sum of applicable weights. Preference uses the selected
local start hour: morning 09:00–11:59, afternoon 12:00–16:59. Buffer saturates at SLOT_BUFFER_MINUTES (default 15)
to the nearest known adjacent booking. Fragmentation is the longest known working
interval after inserting the candidate divided by the previous longest interval.
Earlier score decreases linearly across the provider candidate span. Equal totals
use chronological start/end order after provider deduplication.

Booking evidence is fetched across candidate local days. If unavailable or partial,
buffer and fragmentation are omitted and remaining weights renormalized. No missing
factor is fabricated. Explanations derive from actual factor values; the user still
selects, and fresh availability is checked again before mutation dispatch. These are
heuristic defaults, not learned weights, effectiveness metrics or external free/busy
proof. Recommendation limitations remain attached to typed slot data.

## Additional guests and provider boundaries

The official [create booking contract](https://cal.com/docs/api-reference/v2/bookings/create-a-booking)
for version 2026-02-25 documents one primary attendee and an optional guests email
array. CalPilot implements that capability for existing ordinary supported event
types, not collective/seated/recurring variants or separate bookings for every guest.
The application caps additional guests at ten, validates and deduplicates addresses,
removes primary-address duplicates and includes guest emails in immutable previews.
Mock Mode preserves guests through rescheduling. The live transport sends the
actual guests field and parses returned guest evidence; mutation verification
requires the expected guest set and rescheduling preserves it. Missing/conflicting
participant evidence remains uncertain instead of being retried.

Event-specific guest restrictions remain enforced by Cal.com. No undocumented
restriction flag or guest-calendar availability claim is invented. Guest availability
is not independently checked. Official documentation and HTTP-mocked serialization
are distinct from actual live multi-attendee verification, which is NOT_TESTED.

## Events, diagnostics and verification

New real progress events are plan_created, plan_updated, task_started,
task_completed, task_blocked, plan_completed, summary_calculated and slots_ranked.
Final typed responses carry plan, daily_summary and per-slot recommendation.
Metadata events expose IDs/status/counts, never prompts, raw provider payloads or
participant emails. Normal protected previews/results retain material user facts.
Developer Mode remains sanitized and tracing remains disabled conversation-wide.
The CLI displays task statuses, summary totals and recommendation reasons.

All default suites remain credential-independent. The separately invoked
make verify-openai ARGS=--advanced adds three synthetic contract checks after the
existing two-method diagnostic; it makes paid calls only when explicitly run with
owner credentials. It was not run for Phase 6. --help is now a safe parser-only path.
No real multi-attendee booking or calendar mutation is part of acceptance.
See the [Phase 6 report](../development/phase6-report.md) for exact executed checks.

## Phase 7 evaluation and sanitized observability

The existing services now support isolated synthetic evaluation and bounded explicit
metadata spans while automatic private tracing stays disabled. No product hybrid
mode, schema or scheduling authorization change is introduced. See
[evaluation and observability](evaluation-and-observability.md) and
[Phase 7 report](../development/phase7-report.md) for actual results, model-quality
shortfalls and pending owner-controlled verification. Current delivery status is
in the [Phase 8 report](../development/phase8-report.md).
