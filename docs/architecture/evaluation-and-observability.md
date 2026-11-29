# Evaluation and Privacy-Safe Observability

## Scope

Phase 7 adds evaluation tooling, explicit sanitized spans and quality gates to the
accepted single-Agent modular monolith. No new scheduling product feature, schema,
service or dependency is introduced. The existing conversation-wide and OpenAI
tracing_context(enabled=False) guards remain active even when sanitized export is on.
See [evaluation guide](../../evals/README.md) and [Phase 7 evidence](../development/phase7-report.md).

## Evaluation composition

```mermaid
flowchart LR
    D[Versioned synthetic scenarios] --> R[Bounded evaluation runner]
    R --> F[Mock or typed language fixture]
    R --> O[Explicit opt-in OpenAI adapter]
    F --> C[Existing ConversationService and LangGraph]
    O --> C
    C --> A[Existing confirmation and mutation controller]
    A --> M[Asserted Mock provider only]
    C --> P[Owned random PostgreSQL database]
    C --> S[Dedicated Redis checkpoints]
    M --> E[Deterministic record and port-call assertions]
    E --> J[Sanitized JSON and Markdown reports]
```

The evaluation-only SchedulingFactory override has no live construction path. Test
settings have no Cal.com key, use fixed disposable infrastructure and require an
owned calpilot_eval UUID database. Every provider port is Mock. Fixtures cannot
approve: only unchanged actual scripted user turns use the ordinary human-approval
boundary after those isolation assertions. Seeding is explicitly excluded setup.
Each case has a separate server session and Mock namespace. No owner .env is read
in offline mode. Paid composition reads only configured OpenAI key/model for the
language adapter, never passing them to scheduling. Product modes stay unchanged.

The runner validates all fifty cases before selection. It bounds cases, repeats,
requests and concurrency. A model wrapper and HTTP-attempt guard enforce request
limits; SDK retries are disabled for evaluation. Budget exhaustion is BLOCKED, never
an implicit fallback or success. Failed cases remain in both output formats.
Each report records dataset hash, source hash/revision/dirty state, model, clock policy,
timestamps, limits, outcomes and actual usage. Default CI never runs paid modes.

## Deterministic assertions and metrics

Evaluate typed extraction, expected clarification, observed tool routing, ordered
plans/dependencies, latest replacement UID, actual booking state and task outcomes.
Actual authoritative action/attempt records and independently counted synthetic
mutation-port entries establish dispatch and approval compliance. Never score writes
from optimistic text. Expected safe refusal, clarification and uncertain states are
successful outcomes when their required assertions pass. UNKNOWN is not retried.

Metrics have explicit applicable case denominators, not turn-count inflation. Empty
parameter expectations are excluded. Root and task parameter metrics are separate.
Task completion includes blocked/skipped cases in its denominator. Real extraction
case success is not workflow completion. Error, timing, token and category samples
are explicit; absent usage is null. Dataset development and held-out subsets remain
separate. The baseline paraphrase subset was inspected and is no longer untouched; the small revised-prompt
workflow diagnostic is development evidence only. See the guide for exact formulas.

The broad real-model baseline was below suggested targets. A targeted prompt revision
clarifies ordinary listing versus briefing, shared-date independent meetings and
outer-plan intent. The implementation-stage allowance did not rerun the broad set. Subsequent separately
authorized final verification kept the prompt/evaluator frozen and ran all fifty
extraction cases plus a bounded five-case workflow selection. Literal intent reached
46/50 and required root parameters 30/39; quality targets remain unmet. See the
[full comparison](../../evals/reports/model-quality-comparison.md) for exact metric
comparability, remaining failures and budget-limited workflow coverage. No
production accuracy, cost saving, recommendation effectiveness or scalability claim
is made. Historical live Cal.com evidence is separate from all evaluation results.

## Explicit sanitized export

```mermaid
sequenceDiagram
    participant U as Private turn
    participant G as Tracing guard
    participant B as Observation
    participant L as LangSmith
    U->>G: Run existing workflow with automatic tracing disabled
    G->>B: Actual execution events
    B->>B: Allowlisted enum and numeric metadata only
    G-->>U: Persist authoritative business result
    B->>L: Explicit empty input and output spans within delivery budget
    Note over B,L: Export is best effort and failure never retries scheduling
```

Observation consumes actual interpretation/tool start/end events, never fabricates
missing ends and retains at most eight children plus a root conversation.turn span.
New workflow_metrics/model_usage SSE metadata contains observed duration and actual
returned token counts only. Developer Mode renders those values, plan progress,
action status, recovery status and a random trace reference only after delivery.
Mock has no invented token counts. Private response bodies are never rendered there.

Export allows finite nonnegative bounded numeric fields and strict intent, tool,
status and mode enums. Prompts, provider bodies, names, emails, titles, booking UIDs,
state, exception strings, database URLs and environment dictionaries are excluded.
Only newly generated random span IDs link spans; session/action/request business
identities are not exported. Inputs and outputs are empty. A final export-boundary
allowlist applies again. No arbitrary metadata or nested object can pass through.

The existing locked LangSmith 0.16.2 AsyncClient create_run API is reused. Its
[official create_run contract](https://reference.langchain.com/python/langsmith/async_client/AsyncClient/create_run)
and [tracing context contract](https://reference.langchain.com/python/langsmith/run_helpers/tracing_context)
were reviewed alongside the actual installed source. The transport fixes the API
destination and project, uses one HTTP attempt, 150ms transport timeouts and a 250ms
overall delivery budget. There is no detached queue, worker or new container. Failure
returns false without changing any business state or replaying a mutation. Delivery
is best effort and may be partial; only full observed completion emits trace_delivered.

## Configuration and diagnostic

```sh
# Set through private configuration; never commit the actual key.
CALPILOT_SANITIZED_TRACING=true
LANGSMITH_API_KEY=YOUR_PRIVATE_KEY
LANGSMITH_TRACING=false
```

The project is fixed to calpilot-sanitized. Existing legacy LANGSMITH_PROJECT does
not select a private project or enable automatic tracing. Missing keys leave export
disabled and chat functional. Compose forwards only the explicit setting and key;
automatic tracing remains false. Default configuration and CI require no tracing key.

An owner may separately invoke make verify-tracing ARGS=--send to send one synthetic
metadata-only span. This phase did not perform live LangSmith connectivity; mocked
transport verification is not a delivered trace. Unit tests substitute the actual
SDK HTTPX2 transport, rather than allowing external HTTP from default tests.

## Quality gates and deployment

Existing backend, real-service, frontend, image and browser jobs remain. Backend
quality now validates the dataset and Python lock; the integration job executes
offline evaluation on its dedicated PostgreSQL/Redis. Paid inference and real Cal.com
writes are absent. Sanitized evaluation failure artifacts are retained. Local runs
are distinguished from remote Actions, which remains NOT_TESTED without an observed
run of these uncommitted changes. No automatic push or dispatch is performed.

Historical Phase 7 evidence: all 41 existing diagrams were
rendered locally; representative system, topology, workflow, action state, web
confirmation/SSE, planning and reconciliation images were inspected. Phase 8 reconciles canonical delivery-facing labels with localhost:3000, internal
backend access, actual execution-event SSE and Redis-persisted Mock scheduling.
The evaluation diagram above is an explicit evaluation-only composition, not a
product mode combining paid OpenAI with the normal Mock workspace. Latest measured
quality and its source-snapshot qualification are in the
[Phase 7.1 report](../development/phase7.1-report.md).
