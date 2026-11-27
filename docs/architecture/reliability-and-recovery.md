# Reliability and Recovery

## Implemented scope

Phase 4 adds on-demand ActionRecoveryService and TurnRecoveryService, a shared
ConfirmationService and a durable turn publication fence. They reuse the existing
five PostgreSQL tables, state machine, scheduling services and official Redis saver.
No worker container, queue, second authorization state machine, booking mirror or
custom checkpoint format exists. No dependency or schema migration was required.

RecoveryResult separates VERIFIED_SUCCESS, VERIFIED_FAILURE, INCONCLUSIVE,
PROVIDER_UNAVAILABLE and NOT_APPLICABLE. RecoveryInfo carries safe next actions,
read retry eligibility and whether a new confirmation is required. A verified
provider state is explicitly different from proving this particular request caused it.

## Read-only reconciliation

```mermaid
flowchart TD
    U[UNKNOWN action] --> C[Commit RECONCILING token and read attempt]
    C --> R[Read actual provider facts outside transaction]
    R --> E{Sufficient evidence?}
    E -->|Verified desired state| S[SUCCEEDED]
    E -->|Unavailable or inconclusive| N[UNKNOWN]
    S --> P[Persist sanitized evidence and context]
    N --> P
```

Every reconciliation validates session/mode, archive status, payload integrity and
fresh account ownership. It commits its exclusive claim before external reads.
Finishing requires both RECONCILING and the exact random claim token under a row
lock. Terminal states cannot be overwritten. A stale RECONCILING claim is returned
to UNKNOWN before a fresh read claim; the old worker's token becomes ineligible.
Only a scoped action is processed per request, with bounded provider reads.

Creation requires a durable verified response receipt tied to its mutation attempt:
the actual returned UID is retrieved again and checked against the approved
account, attendee, event type, start, duration and status. The executor validates the
response before saving the small receipt. A similar booking, even a unique exact
match, does not prove operation identity. Without a receipt, up to three bounded
pages are searched and at most five candidate UIDs retained for manual review.
Empty/incomplete lists remain UNKNOWN. No provider idempotency key or unsupported
metadata correlation is claimed. A crash before receipt persistence may therefore
remain uncertain even when creation actually happened.

Cancellation retrieves the exact UID and checks material snapshot identity. An
owned cancelled target establishes the desired state, with causal_proof=false.
Not-found or still-active results remain uncertain. Rescheduling retrieves the
original and a provider-linked replacement, validates the previous-UID relationship,
identity, approved time and duration, and updates latest UID/history. An unrelated
booking is rejected. A same-UID move can verify the approved desired state too.
Provider errors never become definitive operation failure. Current external read
contracts do not prove definitive mutation failure; that outcome is reserved for
the locally fenced, known-undispatched case below.

OperationAttempt rows distinguish kind=mutation from kind=reconciliation. Reads
have dispatch_intent=false and never count as another mutation. Evidence stores
allowlisted outcomes, reason codes, timestamps, candidate IDs, causal classification
and observed duration; never raw provider bodies or attendee emails. Normalized
booking facts returned to the owning user remain structured response data.

## Stale executor fencing

```mermaid
flowchart TD
    C[Committed EXECUTING protocol 2 claim] --> V[Fresh validation]
    V --> G[Lock action and require EXECUTING]
    G --> D[Commit dispatch intent]
    D --> H[One external mutation]
    H --> O[Persist validated response receipt]
    O --> F[Conditional terminal outcome]
    R[On-demand stale recovery] --> Q{Intent exists?}
    Q -->|No and protocol 2| K[FAILED with known non-dispatch]
    Q -->|Yes or legacy protocol| U[UNKNOWN without redispatch]
```

RECOVERY_STALE_SECONDS defaults to 900, with configured bounds 600–86400 seconds.
It is eligibility for recovery, not evidence that a process has stopped. The
execution claim records protocol version 2 and an injected-clock start timestamp.
Immediately before recording intent, the executor locks and checks the action in
the same transaction as the attempt insert. Stale recovery uses the same row lock.
If recovery wins before intent, its FAILED transition fences any later intent
insert. A legacy claim without this protocol cannot be declared unsent.

After intent commits, dispatch may have occurred or a suspended worker may still
send its sole originally approved request. Recovery therefore preserves UNKNOWN;
it never retries or claims remote cancellation of that worker. A late executor
cannot replace an UNKNOWN/reconciliation/terminal state through its old EXECUTING
predicate. Its validated receipt may still support a subsequent read verification.
A terminal result that wins first is reused. No DB transaction/connection spans
provider IO. There is no strict exactly-once guarantee across PostgreSQL and Cal.com.

## Interrupted turn recovery

```mermaid
flowchart TD
    M[Processing user message] --> A{Stale fenced turn?}
    A -->|No| B[Return in-progress guidance]
    A -->|Yes| F[Retire publication token under session lock]
    F --> D{Durable evidence}
    D -->|Pending action| P[Restore immutable preview]
    D -->|Terminal action| T[Recover authoritative result]
    D -->|Uncertain action| U[UNKNOWN and reconciliation guidance]
    D -->|Staged read| S[Reuse saved response]
    D -->|No result| N[Ask user to restate without replay]
```

User messages have request identity, processing status, lease token, start time,
task identity and associated action when known. PostgreSQL session locking still
serializes admission. Every task/response publication validates the current message
lease under a short row lock. Preparation validates that lease inside the same
transaction as action insertion. A retired worker cannot prepare a late orphan
write or overwrite recovered messages/context. These tokens never authorize writes.

The service checks one interrupted turn at entry. It can reuse a saved read response,
an immutable pending action or a durable terminal result; it never replays an entire
user turn. Preparation identity agent:<request UUID> recovers an action committed
before its preview/context was published. Recovered pending actions are redisplayed
and require confirmation; already confirmed but interrupted actions are superseded
without dispatch and require a fresh preview. Expired actions stay expired.
Recovered user/assistant messages are persisted atomically and deduplicated.

Old deployment messages without lease tokens cannot be fenced safely and require
manual review. There is no general administrative force-unlock command. Read results
lost before staging cannot be invented; the user is asked to restate. This is bounded
on-demand recovery, not a background completion or historical summarization system.

## Checkpoint loss

```mermaid
flowchart TD
    P[PostgreSQL task and action] --> V[Validate identity ownership hash expiry]
    V --> Q{Authoritative state}
    Q -->|PENDING| R[Redisplay exact preview]
    R --> G[New thread enters existing approval gate]
    G --> I[Official interrupt then fresh confirmation]
    Q -->|Terminal| T[Reuse durable result and verified latest UID]
    Q -->|Executing or uncertain| U[Recovery or read-only reconciliation]
```

The existing graph has a restore_pending entry directly into its approval node.
It uses official graph invocation, a new server-generated thread and the existing
interrupt mechanism, never fabricated saver records. A missing or inconsistent
approval checkpoint cannot confirm on the same incoming turn. A later explicit
confirmation uses the restored gate and existing execution claim. Completed or
superseded actions are never resumed for execution. Missing clarification fields
come from the durable task. Lost candidate sets refresh actual choices instead of
applying an old ordinal to a new ordering. Ordinals are not trusted across refreshes.

After verified rescheduling recovery, context adopts replacement_booking_uid and
keeps original_booking_uid as history. If only a durable terminal UID is available,
context retains that verified UID and refreshes actual details before pronoun use.
Unresolved actions block new writes but still permit read questions and reconciliation.

Official framework references checked during implementation:
[interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts) and
[persistence](https://docs.langchain.com/oss/python/langgraph/persistence).

## End-to-end identity and approval

```mermaid
sequenceDiagram
    participant U as Trusted user adapter
    participant C as Conversation service
    participant P as PostgreSQL
    participant S as Scheduling service
    U->>C: Request identity and actual input
    C->>P: Admit once and stage exact preview
    U->>C: Text or future button event for exact action
    C->>P: Shared confirmation validation
    C->>S: Execute approved immutable action
    S->>P: Atomic claim then fenced intent
    S-->>C: Grounded result or UNKNOWN
    C->>P: Fenced response publication
```

ConfirmationService accepts ApprovalEvent, not an unbound client boolean. Text
factory validates the exact whole actual UserTurn. Future button adapters must
resolve the server session and displayed action before constructing an event;
this service is not authentication or a public HTTP endpoint. It verifies the
owning task's exact pending reference, action/session/mode/hash/kind, sole pending
state and database expiry, then uses ActionRepository.confirm. Concurrent events
have one winner. Superseded or changed previews reject delayed events. The existing
terminal lifecycle diagnostic remains unchanged.

Identical request identities return/recover their result; changed input under the
same identity is rejected. Preparation reuses the exact scoped idempotency key and
validates request equality before creating a child task. New intentional operations
receive distinct identities even if their natural-language text is identical.
Neither semantic similarity nor Redis leases can authorize or deduplicate writes.

## Evidence-based terminal outcomes

```mermaid
flowchart LR
    A[Reconciliation evidence] --> B{Claim token still current?}
    B -->|No| X[Discard stale recovery result]
    B -->|Yes and verified state| S[SUCCEEDED with causal distinction]
    B -->|Yes and insufficient| U[UNKNOWN]
    P[Protocol 2 and fenced absence of intent] --> F[FAILED before dispatch]
    T[Existing terminal result] --> R[Reuse without provider mutation]
```

Known slot conflicts or changed booking/event facts return clear review guidance
and require a new preview/approval. No alternative slot or target is silently
selected and executed. Local action state and provider accepted/pending/cancelled
status remain distinct. UNKNOWN is never described as success or definitive failure.

## Commands, verification and limits

From the repository root, with infrastructure/migrations ready:

```sh
APP_MODE=mock make chat
APP_MODE=mock make recover ARGS='--mode mock --session SESSION_UUID --action ACTION_UUID'
APP_MODE=mock make recover ARGS='--mode mock --session SESSION_UUID --action ACTION_UUID --reconcile'
```

The normal conversation also accepts recover or reconcile for its unresolved action.
The diagnostic requires an explicit mode matching server configuration, validates
session/action ownership, prints sanitized state/evidence summaries, performs only
external reads and never approves or dispatches. All data access stays scoped to
that session; it is not a general database editor. Do not point isolated tests at
owner data. No real provider experiment or paid model diagnostic is part of Phase 4.

Tests use real disposable PostgreSQL/Redis with controlled provider failures and
actual dispatch counts. They include lost responses, stale tokens/workers, response
publication failure, actual Redis checkpoint deletion, restored previews, delayed
button events, concurrent claims and replacement UID recovery. Packaged failure
injection is test-only and guarded to Mock Mode. No production injection switch or
endpoint is installed. The normal CLI, scoped recovery CLI and privacy guard share
the production application path. See the [Phase 4 report](../development/phase4-report.md).

Logging remains allowlisted and the conversation-wide tracing guard is retained.
Recovery events use correlation IDs, stable event/outcome names, finite numeric
duration/attempt metadata and safe next actions. Full emails, raw prompts, provider
bodies, environment values and hidden reasoning never enter recovery logs. Six new
source diagrams supplement the existing sixteen canonical and six Agent diagrams.
Visual Mermaid rendering is not claimed; no local Mermaid renderer was available.


## Phase 5 browser extension

The React/Nginx workspace now wraps the shared conversation, confirmation and recovery
services with typed REST/SSE transport, local browser security and explicitly scoped
shared Mock scheduling. Existing architecture diagrams and authorization invariants
are preserved. See [web application](web-application.md) for actual contracts and
[Phase 5 results](../development/phase5-report.md) for verification status.
