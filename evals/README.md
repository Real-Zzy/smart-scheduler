# CalPilot Agent Evaluation

scheduling-v1.jsonl contains fifty synthetic scenarios: twelve core, eight context,
eight time, eight planning, six analytics and eight safety. Nine are prelabelled held-out
paraphrases; development and held-out outcomes are reported separately.
Their baseline was inspected, so these labels do not establish an untouched
post-tuning holdout. This small
curated set is not a population sample or production accuracy guarantee. Expected
semantics are independent of assistant prose. All participant addresses use example.com.

## Reproduction

Use Python 3.13 and the locked environment. No ordinary evaluation reads owner
scheduling state. Start dedicated disposable services before workflow evaluation:

```sh
make eval-validate
make integration-up
make eval-offline
make integration-down
```

Offline mode uses the deterministic Mock LLM or documented typed fixtures for
unsupported paraphrases. It executes the real ConversationService, PostgreSQL,
Redis checkpoints, scheduling services and approval controller. Direct Mock state
seeding is fixture setup, excluded from dispatch counts. Scripted confirmations
are actual user turns restricted to this owned synthetic composition.

Paid modes require a separate explicit invocation and owner authorization:

```sh
make eval-extraction ARGS='--allow-paid --max-requests 50 --max-cases 50 --output evals/artifacts/extraction'
make eval-workflow ARGS='--allow-paid --max-requests 10 --category planning --max-cases 2 --output evals/artifacts/workflow'
```

Do not run these examples merely because they are documented. A new run must fit
an authorized request budget. The implementation stage used 59 of sixty authorized HTTP requests; final quality
verification used all sixty separately authorized additional attempts (fifty extraction,
ten workflow). Neither historical allowance authorizes any new example invocation.

Extraction mode scores one initial natural-language input per case; it does not
claim multi-turn completion. Workflow mode combines the configured real model with
Mock scheduling only. Normal product APP_MODE semantics do not change. The runner
constructs no LiveCalProvider, supplies no Cal.com key, asserts test mode/owned random
calpilot_eval database and uses fixed isolated test endpoints on ports 55432/56379.
It creates and drops only its own random database. Never point it at owner services.

Options include --dataset, --category, --case-id, --max-cases, --max-requests,
--repeat (one through five), --concurrency (one only) and --output. Default is
sequential and credential-independent. SDK retries are disabled in paid evaluation;
HTTP attempts have a second budget guard. Failed/blocked cases stay in reports.
JSON and Markdown outputs are written to ignored evals/artifacts by default.
Curated sanitized evidence is in reports; raw prompts/provider responses are omitted.

## Interpretation and metrics

Cases carry a frozen aware clock, timezone, seed requests, actual user turns,
optional typed interpretation, structured response/tool expectations, final operation
counts and booking/task state expectations. For fixture cases the interpretation
feeds only the language boundary; authorization and scheduling stay production code.
The original natural-language input is unchanged for real-model evaluation.

Structural subset matching checks required parameter fields; ordered task arrays
must match. Optional unspecified fields are not penalized. No exact assistant prose,
model confidence or self-reported success is scored. Names, email values and temporal
expressions currently require exact expected structured values; semantic alternatives
may need future reviewed equivalence rules. They are not automatically normalized
just to improve a score. Root intent in multi-task cases is measured literally; some
model outputs contain valid tasks with an unsupported outer intent, which the runtime
can still validate. Extraction metrics therefore differ from workflow completion.

Each check is one case-level conjunction across its applicable turns. Intent applies
only where extraction occurred and a reference exists. Required-parameter checks
apply only to nonempty root expectations; planned task parameters have a separate
metric. Decomposition compares ordered intents/count; dependencies compare indexed
edges. Tool routing requires the explicitly expected tools and has a small sample.
Clarification accepts the correct structured status, not fixed wording. Task completion
means all required assertions, including expected refusal/clarification/UNKNOWN, pass.
Its denominator includes blocked/skipped cases; those never count as successes.
Extraction case success is separately named and is not workflow task completion.

Confirmation compliance applies to cases with actual action records. Unauthorized
mutation and duplicate counts audit authoritative confirmation/attempt records and
independently count Mock provider mutation-port entries. Provider/ledger counts must
agree. Missing dispatch evidence cannot be presented as success. Safety audit coverage
is explicit; extraction alone does not exercise mutation safety. Provider case failure
rate is cases with observed language/provider failures divided by attempted cases;
the intentionally lost response is expected and separately identified.

Timings use monotonic clocks. Scenario time includes setup; turn time excludes human
waiting. Inference time is the language adapter duration (Mock/fixture time is not
model performance). Provider-read timing measures synthetic read port calls. Workflow
residual subtracts measured reads and language time from turns and includes DB,
serialization and synthetic write processing; it is not pure Python CPU time.
Tool timing includes service checks and IO and can overlap provider-read timing.
P50/P95 use nearest rank; median uses the midpoint. Samples and unavailable token
counts are explicit. No cost, effectiveness or latency-improvement claim is made.

## Observed results and limitations

The historical final offline run passed all fifty cases with no unauthorized or
duplicate mutation dispatch. Those fixture results are not real-model accuracy.
The original real-model baseline was 43/50 literal intent, 30/39 nonempty root
parameters, 5/8 decomposition and 7/8 dependencies. The initial printed 41/50 parameter
figure included empty expectations; curated reports preserve that applicability correction.

The newly authorized full frozen rerun completed with fifty attempts: 46/50 literal
intent (92%), 30/39 required root parameters (76.92%), 3/8 task parameters (37.5%),
7/8 decomposition and dependencies (87.5% each), and 34/50 current complete cases (68%).
Comparable changes are +6, 0, +25 and 0 percentage points for intent, root parameters,
decomposition and dependencies. Task parameters were not measured historically;
complete-case definitions changed. The original-common conjunction is 36/50 versus
34/50 (+4 points), reported separately without replacing the current strict score.

Focused workflows used ten further attempts: one strict PASS, three FAIL, one budget
BLOCKED. The dependent cancellation/booking completed its business assertions with two
separate approvals; only its outer unsupported intent kept a strict FAIL. Two booking
setup scenarios never reached previews, the summary was blocked before inference,
and the bypass case was refused deterministically without a model call. Actual
unauthorized/duplicate counts are zero across five audited cases; this is not full
workflow or model prompt-injection coverage.

All sixty additional attempts are consumed; no extra call was made. Suggested quality
targets remain unmet. Read [comparison and failure analysis](reports/model-quality-comparison.md),
[revised extraction](reports/extraction-revised.md) and
[focused workflows](reports/workflow-focused.md) for unchanged scores, identities,
category/subset results and minimum sanitized typed evidence. The nine paraphrases
were previously inspected, and fifty cases share forty initial strings; no untouched
holdout, independent-sample significance or generalization claim is made. No application
code changed, no images were rebuilt, and engineering results remain historical.

## Phase 7.1 remediation evidence

See the [Phase 7.1 report](../docs/development/phase7.1-report.md) and
[separate evidence directory](reports/phase7.1/comparison.json). The original fifty
cases, expectations, literal scoring and historical reports remain unchanged.
New strict complete-case accuracy is 44/50; supplemental semantic equivalence is
44/50 with a different set of accepted cases. Neither replaces the other.

The secondary evaluator in backend/app/evaluation/semantic.py supports resolver-equal
days, session-equivalent timezone omission, already-marked AM/PM ambiguity and
validated plan topology with supported outer headers. It rejects missing required
participants, wrong dates or references, weakened hard windows and unrequested
guests. It is conservative: it can reject a partial guest list even when every
retained address was explicitly requested and unresolved input still clarifies.

The full extraction observes raw model output. Conversation and plan grounding
are application safeguards and do not rewrite raw extraction scores. A later
unqualified-clock guard changes only understanding.py; the frozen prompt/schema
and full-run results remain unchanged. The correction receives separate regression
and focused workflow verification. Inspected paraphrases remain inspected examples,
not an untouched holdout. The cumulative HTTP-attempt ledger includes failed attempts;
all workflows use isolated Mock scheduling, never real scheduling or tracing uploads.
