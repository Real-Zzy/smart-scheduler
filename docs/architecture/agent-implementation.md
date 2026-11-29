# Phase 3 Conversational Agent Implementation

## Historical Phase 3 implemented scope

One language-understanding provider feeds deterministic LangGraph scheduling
workflows. Resources.conversation() lazily shares the OpenAI client in Live Mode;
Mock Mode creates only MockLLMProvider. PostgreSQL stores conversation messages,
structured assistant responses and the active task context. The existing official
AsyncRedisSaver stores graph checkpoints, using mode/session/turn thread identities.
There are no chat HTTP endpoints, SSE, frontend, production multi-agent workflow,
background recovery worker or general-purpose tool executor.

## Actual control flow

The conversation service admits a user turn under a short PostgreSQL session row
lock and records its request identity before inference. The lock/transaction is
released before model or scheduling requests. A typed native function call supplies
an intent and extracted parameters. Deterministic validation merges follow-ups,
resolves calendar meaning and routes only approved scheduling services. This is a
finite high-level scheduling request tool, not an unrestricted model tool loop.
Missing values, ambiguity and multiple independent operations cause clarification.

```mermaid
flowchart TD
    A[Admit actual user turn in PostgreSQL] --> B[Check trusted consent or rejection]
    B --> C[Typed language interpretation when needed]
    C --> D[Validate and route scheduling request]
    D --> R[Read-only graph]
    D --> W[Write workflow graph]
    R --> S[Persist grounded response]
    W --> S
```

The write graph has three nodes. Workflow resolves entities/time, calls typed
read services and either returns clarification or prepares one immutable action.
Preparation and durable context saving finish before the approval interrupt node.
The service checks raw actual user input and authoritative action state before
issuing Command(resume=...). The execution node reloads the PostgreSQL task and
requires its pending identity to match the checkpoint before invoking Phase 2.

```mermaid
flowchart TD
    S([START]) --> W[workflow]
    W -->|Missing data or candidate selection| E([END])
    W -->|Prepared pending action| A[await_approval]
    A --> I[Official interrupt]
    I -->|Trusted service Command resume| X[execute_authorized]
    X --> E
```

Read-only turns use a bounded single-node list_bookings graph under a separate
read-turn thread. This permits read interruption without resuming or changing the
pending write graph. Both language providers use these same graphs and services.
The typed state carries session/mode/task/turn identity, bounded step budget,
extraction, active context and structured response. Credentials and raw provider
responses never enter graph state.

```mermaid
flowchart TD
    P[Active write clarification or approval] --> Q[Read-only user question]
    Q --> R[Read graph and typed BookingService]
    R --> O[Grounded complete or partial result]
    O --> C[Resume or continue original write]
    C --> P
```

## Language provider and tools

LLMProvider.interpret accepts one bounded user message and only the active workflow
name; full histories, calendar payloads and credentials are not sent to OpenAI.
OpenAILLMProvider uses ChatOpenAI with strict Pydantic function calling. The returned
IntentExtractionResult selects BOOK, LIST, CANCEL, RESCHEDULE or finite follow-ups,
with typed temporal and reference fields. No model field can carry an authoritative
UID, action identity or execution outcome. Python drives account/catalog matching,
availability, listing/detail retrieval and action preparation through Phase 2.
Mutation methods are never bound as freely executable model tools.

OPENAI_MODEL is required in Live Mode, with no fallback. The recommended configured
model gpt-5.4-mini uses documented reasoning_effort=none; other model strings omit
that model-specific option. No temperature/top_p is sent. One shared async HTTP
client disables redirects/proxy inheritance, uses a 20-second per-request timeout,
one SDK retry and a 43-second total inference bound. Errors expose stable codes
only. Request correlation is forwarded and usage/latency are retained when returned.
LangSmith tracing is explicitly disabled around the conversation graph and private
inference calls, including when environment flags enable tracing elsewhere.

The explicit make verify-openai diagnostic makes two synthetic inference operations:
strict JSON-schema extraction and native function/tool calling. Each is bounded by
the same retry/timeout policy. It never imports scheduling execution or calls Cal.com.
It is excluded from make check and CI. Model refusal, malformed output, inaccessible
models, timeouts and rate limits fail without silent mode/model substitution.

Sources checked during implementation:
[ChatOpenAI](https://docs.langchain.com/oss/python/integrations/chat/openai),
[official interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts) and
[GPT-5.4 mini](https://developers.openai.com/api/docs/models/gpt-5.4-mini).
Live evidence and exact local results are in the [Phase 3 report](../development/phase3-report.md).

## Confirmation and recovery

Only an actual UserTurn's whole trimmed text can approve: Confirm, Yes, confirm it,
Go ahead, Yes, book that time, or the exact CONFIRM plus pending action identity.
Matching is case-insensitive for the finite phrases, with final period/exclamation
allowed. Yes alone, quotations, hypotheticals, model-generated confirmation and
provider text never authorize execution. Exactly one applicable PENDING action,
matching session/mode/hash/kind and unexpired durable state are required. Existing
ActionRepository.confirm and MutationExecutionService remain the sole durable
consent/claim/dispatch authority. The terminal Phase 2 diagnostic is unchanged.

```mermaid
sequenceDiagram
    participant U as User
    participant C as Conversation service
    participant G as Graph
    participant P as PostgreSQL
    participant S as Scheduling service
    G->>P: Prepare immutable action and save context
    G-->>U: Preview and interrupt
    U->>C: Explicit whole-turn approval
    C->>P: Validate pending identity and confirm
    C->>G: Command resume
    G->>P: Reload task and validate checkpoint association
    G->>S: Execute through existing Phase 2 boundary
    S->>P: Commit authoritative execution claim
    S-->>G: Grounded result or UNKNOWN
```

No, Don't book it and Cancel that request reject the proposal, not an existing
meeting. Material changes supersede it and require a fresh preview and approval.
Expired actions cannot execute or have their lifetime extended. Read questions
never authorize a write; another independent write must wait or explicitly modify
the active request. UNKNOWN clears the active booking reference and is never
retried. A stale/missing checkpoint or interrupted processing fails closed for
manual review rather than guessing or replaying an external write.

User/assistant messages and structured results reuse existing tables. Session row
locking serializes admission across processes; a durable request-ID lookup returns
the prior response for duplicate submissions and rejects changed input under an
existing identity. A processing marker blocks overlapping turns even after a
process crash. It has no automatic reclaim policy in Phase 3: manual review is
required. No DB connection spans inference, provider IO, interrupt or user input.
Normal pending workflows recover through a new service instance using PostgreSQL
context and official Redis checkpoints. Redis loss cannot create consent.

```mermaid
flowchart LR
    U[User request identity] --> P[PostgreSQL admission and messages]
    P --> T[Task parameters: authoritative context]
    T --> G[LangGraph turn]
    G --> R[Official Redis checkpoint]
    R --> N[New service instance]
    T --> N
    N --> V[Validate durable pending action before resume]
```

## Time and contextual references

Python resolves the extracted temporal structure using an injectable clock and
IANA zones. Internal comparisons/transport use aware UTC. UI display uses the
selected timezone with offsets/labels. Weeks start Monday. This weekday means the
weekday in the current Monday–Sunday week; next weekday means that day in the next
week; an unqualified weekday is today or the next occurrence. Morning is 09:00–12:00,
afternoon 12:00–17:00. Broad windows query actual slots; up to three chronological
candidates are shown by default (explicit supported counts 1–10). Slots are never
invented. Yesterday is supported for reads; past mutations are rejected. Missing
AM/PM and DST repeated/nonexistent times require clarification, never silent folds.
Explicit timezone overrides apply to the request; the saved session zone is retained.

Entity resolution uses verified attendee/title/date/time matches, latest verified
booking and the exact most recently presented candidate ordering. Ambiguity needs
selection. Candidate sets expire after five minutes and selected meetings/slots
are refreshed before preparation. Reads preserve pagination/completeness flags;
Cal.com booking absence does not describe every external calendar event.

```mermaid
flowchart TD
    B[Verified booking original UID] --> R[Separately approved reschedule]
    R --> V[Verified result replacement UID and previous UID]
    V --> C[Update latest booking and invalidate candidates]
    C --> U[User: cancel it]
    U --> P[Retrieve replacement and prepare cancellation]
    P --> A[Fresh independent approval]
```

## Mock language examples and limits

Mock Mode uses deterministic English phrase rules, not general natural-language
understanding. It supports the examples below, numeric/first/second/third candidate
selection, name is / named / with attendee extraction, explicit email addresses,
minute durations, ISO dates and common calendar expressions above. Use explicit
AM/PM or HH:MM. Unsupported/unrecognized language asks for clarification/help;
there is no external-model fallback. Complex attendee aliases, arbitrary custom
field language and broad linguistic accuracy are not promised.

Example from a fresh mock session, choosing a future weekday:

```text
Book a 30 minute meeting next Monday at 1 PM with Synthetic Founder, founder@example.com in UTC
Confirm
List my meetings next week
Move it one hour later
Go ahead
Actually, cancel it
Confirm
```

Missing-information example:

```text
Book a 30 minute meeting tomorrow afternoon
List my meetings tomorrow
name is Synthetic Founder, founder@example.com
2
No
```

Choose actual candidate numbers from the displayed response. Mock availability is
synthetic UTC weekday 09:00–17:00, not a claim about real calendars. It persists per
mock session in the existing Redis namespace. CLI commands are make up, make chat,
and make chat ARGS='--session SESSION_UUID'. Do not change a session's mode on resume.

## Original Phase 3 limits and deferred work

The following limits describe the Phase 3 baseline; later extensions below supersede them.
No advanced multi-intent planner, automatic interrupted-turn reclaim, UNKNOWN
reconciliation, historical summarization, LangSmith UI, preferences or formal
accuracy benchmark is implemented. Private external strings are treated as data;
models receive no provider titles or tool-output instructions. Finite schemas,
server-selected identities, raw-turn consent checks and PostgreSQL guards enforce
safety independently of prompts. Public chat/confirmation transport and frontend
remain future phases. Do not start Phase 4 without a separate instruction.

## Phase 4 reliability extension

The earlier no-reclaim behavior above describes the original Phase 3 boundary.
Phase 4 adds fenced, bounded turn recovery and an approval-only graph entry for
missing checkpoints. Current reconciliation evidence, shared confirmation events,
latest-UID repair and legacy/manual limits are in
[reliability and recovery](reliability-and-recovery.md). The six Agent diagrams
remain preserved; the original write workflow and its trusted execution boundary
are reused rather than replaced. No public transport or background worker is added.

## Phase 5 browser extension

The React/Nginx workspace now wraps the shared conversation, confirmation and recovery
services with typed REST/SSE transport, local browser security and explicitly scoped
shared Mock scheduling. Existing architecture diagrams and authorization invariants
are preserved. See [web application](web-application.md) for actual contracts and
[Phase 5 results](../development/phase5-report.md) for verification status.

## Phase 6 advanced extension

The same shared service now coordinates bounded persisted plans and independent
mutation approvals, deterministic daily summaries, explainable provider-slot ranking
and primary-attendee/additional-guest contracts. No new Agent, service container or
schema migration is introduced. See [advanced features](advanced-agent-features.md)
and [Phase 6 results](../development/phase6-report.md) for verified scope and limits.

## Phase 7 evaluation and sanitized observability

The existing services now support isolated synthetic evaluation and bounded explicit
metadata spans while automatic private tracing stays disabled. No product hybrid
mode, schema or scheduling authorization change is introduced. See
[evaluation and observability](evaluation-and-observability.md) and
[Phase 7 report](../development/phase7-report.md) for actual results, model-quality
shortfalls and pending owner-controlled verification. Phase 8 is not started.

## Phase 7.1 language and context contracts

The shared ConversationService and bounded plan coordinator now ground typed proposals
in actual user input before merging. Explicit current user fields override existing
validated task fields; omitted/default model values preserve them. Provider-verified
booking identity remains authoritative, and a changed target clears the pinned UID
before a fresh lookup. Displayed candidates retain their original expiration and
identity checks for explicit ordinal selection. Rescheduling still tracks only the
latest verified replacement UID.

Primary attendee fields describe the new booking participant. Additional guests need
an explicit user guest clause and validated email addresses. guest_change distinguishes
unchanged/add/remove/replace; clear_fields expresses bounded explicit removal rather
than treating omitted values as removal. Changes to a pending action supersede its
immutable preview and require fresh approval. Pending bare-email, numeric-duration,
validated-timezone and exact-candidate replies use narrow deterministic clarification;
new intents, read interruptions and multi-field text still use typed interpretation.

Relative days remain expressions for the trusted Python clock/timezone resolver.
Unqualified morning/afternoon windows remain hard constraints; explicit flexibility
can supply preferences. A user clock such as "at 2" requires AM/PM clarification even
when the model supplies 14:00 without ambiguity. Literal title filters are separate
from participant, ordinal and pronoun references. These are conservative bounded
checks, not a replacement natural-language parser or a consent mechanism.

Raw-model extraction metrics stay independent of these application safeguards.
The [Phase 7.1 report](../development/phase7.1-report.md) separates the frozen model
snapshot from the later application-only clock guard and its focused verification.
