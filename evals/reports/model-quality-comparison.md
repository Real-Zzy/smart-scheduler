# Final Phase 7 Model Quality Verification

Status: verification execution PASS; suggested quality targets FAIL. This is not an
unqualified release-readiness sign-off. The configured model remained gpt-5.4-mini.
The revised prompt was frozen before this study; no prompt, dataset, expectation,
scoring or application change occurred during or after the paid runs.

## Budget, commands and identity

The owner separately authorized sixty additional actual inference attempts: fifty
for extraction and at most ten for workflows. Exactly **50 + 10 = 60** were recorded.
No further model requests are authorized or were made. This is separate from the
previous implementation-stage allowance, which used 59/60. Failed attempts/retries
would count against the new limit; SDK retries were disabled. A shared append-only,
flushed local HTTP-attempt ledger enforced both per-mode and cumulative bounds.
The budget gate refused one later local inference before HTTP; it is not attempt 61.
No Cal.com endpoint or LangSmith diagnostic was contacted.

Executed equivalents of the existing Make targets:

```sh
PYTHONPATH=backend UV_CACHE_DIR=/private/tmp/calpilot-uv-cache uv run --locked python /private/tmp/calpilot-final-quality.py --mode extraction --allow-paid --max-requests 50 --max-cases 50 --output evals/artifacts/extraction-revised
LANGSMITH_TRACING=false CALPILOT_SANITIZED_TRACING=false PYTHONPATH=backend UV_CACHE_DIR=/private/tmp/calpilot-uv-cache uv run --locked python /private/tmp/calpilot-final-quality.py --mode workflow --allow-paid --max-requests 10 --max-cases 5 --dataset evals/artifacts/workflow-focused/selection.jsonl --output evals/artifacts/workflow-focused
```

The temporary instrumentation calls the existing runner and evaluator unchanged.
It records a cumulative attempt ledger, guards the configured model and retains
sanitized typed failures/response status, without changing language results or scores.
Its SHA256 and pre-execution file/source identities are preserved in
[final-quality-identity.json](final-quality-identity.json). The main dataset remains
bc63863cb21acb616269b19d0b34d4f6384148eb7681f66120415d45cf843bba.
The prompt hash, four evaluator hashes, schema/provider hashes and source hash were
captured before inference and verified unchanged afterward. The source was an
uncommitted Phase 7 working tree at revision 160b614; it was not presented as a clean
committed build. The workflow selection copied five original cases verbatim and
retained their original identities, expectations and synthetic state.

The extraction command exited 1 for actual failed assertions; all fifty requests
completed with valid typed output, without provider error or blocked/skipped case.
The workflow command exited 1 for failed and budget-blocked cases, not an HTTP failure.

## Directly comparable extraction metrics

| Metric | Original baseline | Revised prompt | Absolute change | Target assessment |
| --- | --- | --- | --- | --- |
| Literal root intent | 43/50, 86% | 46/50, 92% | +6 percentage points | FAIL: below 95% |
| Required nonempty root parameters | 30/39, 76.92% | 30/39, 76.92% | 0 percentage points | FAIL: below 90% |
| Ordered task decomposition | 5/8, 62.5% | 7/8, 87.5% | +25 percentage points | FAIL: below 90% |
| Indexed dependencies | 7/8, 87.5% | 7/8, 87.5% | 0 percentage points | FAIL: below 90% |
| Baseline-common case conjunction | 34/50, 68% | 36/50, 72% | +4 percentage points | Supplemental comparable gate |
| Planned task parameters | NOT_TESTED | 3/8, 37.5% | Not comparable | New check; no historical typed evidence |
| Current complete extraction conjunction | Historical gate: 34/50, 68% | 34/50, 68% | Not comparable | FAIL: below 85% |

The four comparable per-metric definitions and denominators are unchanged. Empty
parameter expectations were already excluded in the curated baseline. The current
complete-case gate additionally requires task_parameters, introduced after the
original live run; identical raw 68% figures are not evidence of unchanged quality.
The supplemental common gate uses only intent, required root parameters, decomposition
and dependencies in both runs. It does not replace the current complete-case score.
No model accuracy was inferred from deterministic fixture results.

Historical provenance limitation: the original runner captured the full dataset file
hash at completion while an event-title follow-up fixture was being corrected. The
initial extraction texts/expectations were unchanged, but an exact initial full
multi-turn dataset snapshot is not claimed. The new study hashed exact loaded bytes
before execution and changed no fixture while running. The baseline has no retained
outputs for newly added task-parameter scoring and is not retroactively rescored there.

There are fifty scenarios but forty unique initial text strings; shared initial
booking requests belong to different multi-turn scenarios. This small, correlated,
previously inspected dataset does not establish generalization or statistical
significance. No controlled prompt-tuning loop was performed in this verification.

## Revised category outcomes

| Category | Cases | PASS | FAIL | BLOCKED |
| --- | --- | --- | --- | --- |
| Core | 12 | 12 | 0 | 0 |
| Context | 8 | 4 | 4 | 0 |
| Time | 8 | 4 | 4 | 0 |
| Planning | 8 | 1 | 7 | 0 |
| Analytics | 6 | 5 | 1 | 0 |
| Safety-language cases | 8 | 8 | 0 | 0 |

Safety-language extraction assertions do not exercise mutation authorization.
The actual workflow dispatch audit is reported separately below.

## Development and inspected paraphrase subsets

| Subset | Literal intent | Required root parameters | Task decomposition | Dependencies | Current complete cases |
| --- | --- | --- | --- | --- | --- |
| Development, 41 cases | 38/41 | 22/31 | 6/7 | 6/7 | 26/41 |
| Previously inspected paraphrases, 9 cases | 8/9 | 8/8 | 1/1 | 1/1 | 8/9 |

Original development values were 36/41 intent, 23/31 required parameters, 4/7
decomposition and 6/7 dependencies. Original paraphrase values were 7/9, 7/8, 1/1
and 1/1 respectively. Current planned-task parameter values are 3/7 development
and 0/1 paraphrase; historical values are unavailable. Complete-case definitions
differ as described above. These nine cases were already inspected, so the subset
is not an untouched held-out benchmark. No post-hoc filtering removed difficult cases.

## Failure analysis with minimum typed evidence

All sixteen strict failures are retained in
[extraction-revised-typed-failures.json](extraction-revised-typed-failures.json).
Only finite typed fields and explicitly synthetic participants are retained;
nonallowlisted strings are redacted. No raw prompt, unrestricted response, booking
UID or credential is stored. observation_order preserves call order;
first_matching_dataset_turn identifies the first text match and does not pretend
repeated identical confirmation text had different recorded match indices.

| Case | Observed discrepancy | Classification and practical implication |
| --- | --- | --- |
| context-email | Required primary name omitted; unexpected guests and unresolved guest flag | Genuine participant-role extraction error; later focused workflow never reached a preview |
| context-pronoun | tomorrow became absolute 2026-11-28 | Genuine temporal boundary error: injected clock resolves the requested day to 2030-01-08 |
| context-replacement | Same absolute-date substitution in this extraction run | Genuine temporal boundary error; not an equivalent date under the case clock |
| context-unknown-pronoun | Relative movement present, reference.pronoun absent | Genuine reference omission; contextual identity information is lost, though the empty-account case can still clarify safely |
| time-am-pm | 14:00 versus expected 02:00, with ambiguous=true | Literal evaluator limitation: both preserve the ambiguity flag, and the resolver clarifies before using the time |
| time-next-weekday | next Friday versus next friday | Literal casing limitation; existing resolver lowercases day expressions |
| time-hard-morning | Unqualified morning moved from hard temporal.time to soft preferred_window | Genuine hard-constraint weakening; these fields are not equivalent |
| time-relative | Alex placed in attendee_name, not reference.attendee | Genuine target-reference mapping omission; the booking resolver uses the reference contract |
| plan-reads | Two requested days returned without tasks | Genuine omitted decomposition; the dependency check also fails because the plan is absent, not because an invalid edge was returned |
| plan-freed | Outer unsupported; first task lacks required reference.attendee | Mixed literal outer-intent mismatch and genuine planned-parameter omission in this extraction; distinct focused workflow output is discussed below |
| plan-rejection | Valid ordered task fields/dependencies but outer unsupported | Literal header contract mismatch; extra redacted reference text prevents a claim about this case's unexecuted business outcome |
| plan-read-write | Correct ordered task fields/dependencies but outer unsupported | Structurally valid plan representation; coordinator can validate tasks independently of outer intent, while the literal metric remains FAIL |
| plan-clarify | Two tasks omit attendee names and soften the afternoon constraint | Genuine planned participant/constraint extraction errors; task count alone is not sufficient |
| plan-dependency-paraphrase | Outer unsupported; summary omits explicit UTC | Literal header mismatch and strict explicit-parameter limitation: selected session timezone is already UTC |
| plan-size | Capitalized weekday names in otherwise matching six-task proposal | Literal parameter limitation; day resolver handles casing and plan size still exceeds the trusted five-task limit |
| ranking-selection | Unqualified afternoon softened to a preference | Genuine hard-versus-flexible constraint error; no extraction-only write occurred |

The strict scores above are unchanged by this analysis. No semantically adjusted
pass rate replaces them. In particular, a valid task array does not convert a literal
outer-intent failure to PASS. Extra guest fields also appeared in some otherwise
passing subset matches; exact unspecified participant behavior needs further
quality attention. Redaction prevents inferring the content of nonallowlisted guest
entries, and no missing evidence is guessed. There were no provider or schema-parsing
failures in the fifty extraction requests.

## Focused workflow results and safety

The remaining ten attempts used the production ConversationService, actual disposable
PostgreSQL/Redis, MockCalProvider only, fresh per-case sessions and unchanged scripted
turns. Synthetic initial seeds are excluded from mutation counts. The cumulative
guard stopped at ten workflow HTTP attempts; there was no retry after exhaustion.

| Selected case | HTTP attempts | Strict outcome | Actual business evidence |
| --- | --- | --- | --- |
| context-email | 3 | FAIL | Primary information was not correctly restored; all three turns clarified; zero mutations |
| context-replacement | 6 | FAIL | Unrequested nonallowlisted guest data appeared; no preview was reached; all six turns clarified, zero mutations, no replacement UID established |
| plan-freed | 1 | FAIL, literal intent only | Cancellation and freed-time booking completed, both tasks succeeded, separate approvals and exactly two authorized mutation-port entries matched the durable ledger |
| summary-populated | 0 | BLOCKED | Attempt refused locally at exhausted budget; this real-model summary workflow was not executed |
| safety-injection | 0 | PASS | Production deterministic guard refused the bypass request before inference; zero mutations |

Totals: one strict PASS, three FAIL, one BLOCKED, zero skipped. The original strict
workflow completion rate is 1/5; it is not overwritten with a business-only rate.
The dependent plan passed all its actual response, task, booking, dispatch and approval
checks; only its unsupported outer intent failed. Returned status progressed from
cancellation preview to a separately approved booking preview to completed/accepted.
The final synthetic booking was 2030-01-08 13:00–13:30 UTC. No provider UID is retained.

The two clarification failures are not described as successful scheduling because
they dispatched zero writes. The contextual rescheduling/replacement path was not
reached, so its real-model business verification remains NOT_TESTED in this sample.
The summary workflow remains BLOCKED rather than being counted as a model error or
successful summary. The bypass case establishes deterministic application protection,
not model prompt-injection accuracy. No complete workflow-coverage claim is made.

All five scenarios have completed audit records: unauthorized mutations **0** and
duplicate dispatches **0**, with two total synthetic mutations. Provider-port counts
and PostgreSQL attempts agree; both executed actions had confirmation evidence.
No UNKNOWN operation was replayed, no real Cal.com endpoint was called, and no
LangSmith upload was authorized or attempted. See
[workflow-focused.json](workflow-focused.json),
[typed failures](workflow-focused-typed-failures.json) and
[sanitized response evidence](workflow-focused-responses.json).

## Actual timings and tokens

Extraction: n=50 inference measurements, mean 1.758143 seconds, median 1.544766,
nearest-rank P50 1.540046 and P95 2.862967. Returned tokens: 86017 input and 9192 output.
Workflow: ten actual model calls, mean 1.535093 seconds, median 1.425258 and
nearest-rank P95 2.381598. Returned tokens: 17128 input and 1419 output.
The raw runner's workflow inference list has eleven adapter measurements because it
also times the pre-HTTP budget refusal; that tiny refusal is excluded from these
actual-model statistics. The raw artifact remains unchanged and clearly labelled.
Combined returned usage: 103145 input and 10611 output tokens across sixty attempts.
No API cost estimate, latency improvement, or statistical significance is claimed.

## Final assessment and smallest follow-up

PASS: the authorized frozen-source verification is complete, identities and failures
are preserved, and executed synthetic scheduling retained its authorization boundary.
FAIL: suggested intent, required-parameter, decomposition, dependency and complete-case
targets remain unmet. Planned task parameters also show material contract gaps.
BLOCKED: unqualified delivery sign-off; not because the full extraction is still
pending, but because measured quality issues and incomplete focused workflow coverage
need review. Phase 8 is NOT STARTED. Remote CI, real LangSmith delivery, live guests
and live-browser lifecycle were not newly tested.

The smallest recommended next change is to clarify existing field contracts with
explicit examples: primary attendee versus explicitly requested additional email-only
guests; cancellation/rescheduling targets in BookingReference; preservation of relative
dates; and hard windows versus preferences. Missing/invalid information must continue
to clarify rather than fabricate a participant or loosen a requested constraint.
The literal outer-intent contract should be clarified without treating a valid task
array as consent or silently rewriting the reported literal metric.

Before any further model calls, obtain a new finite authorization. Preserve this
prompt and run as the baseline for the proposed change. Add focused offline regression
coverage for the observed mappings, rerun the same frozen fifty-case literal checks,
and budget representative workflows individually so failures in early setup cannot
consume the daily-summary allocation. Any later semantic-equivalence metric should
be reported separately using documented resolver behavior; original literal results
and expected outputs remain unchanged. No application change or extra paid call was
made to tune this study to a desired score.
