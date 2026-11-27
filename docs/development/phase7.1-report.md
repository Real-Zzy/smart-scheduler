# Phase 7.1 Reliability Remediation Report

Date: 2026-11-27. Scope: language contracts and deterministic context reliability only.
Phases 0–6 remain accepted. Phase 8 is NOT STARTED and requires separate authorization.

## 1. Root causes and retained evidence

Historical real-model workflows lost primary attendee context and introduced unresolved
or unrequested guest information. Full-default context patches could overwrite validated
values; the old email-follow-up branch could redirect a primary email into guests.
Participant targets were sometimes placed in new-booking fields. Model-generated dates,
soft preferences and title filters could conflict with explicit user language.

The new seeded workflow reproduced an additional application defect: resetting a changed
booking reference also discarded the displayed candidate set, preventing a new ordinal
reschedule from resolving. The failed five-request run dispatched no mutation. A separate
title-filter issue is addressed conservatively for generic reference phrases.

The frozen extraction later exposed omitted AM/PM ambiguity for "at 2". This required an
application-only correction after that run. Other strict discrepancies concern outer
intents, casing or unsupported paraphrases and are not automatically production defects.
All earlier reports are preserved byte-for-byte; new evidence lives under
[Phase 7.1 evidence](../../evals/reports/phase7.1/comparison.json).

## 2. Files and field contracts

Changes are confined to understanding.py, the typed Agent schema, live language prompt,
provider reference context, ConversationService, PlanCoordinator, a separate semantic
evaluator, focused tests and documentation. No dependencies, migrations or scheduling
provider interfaces change. The single Agent, modular monolith and existing graph remain.

Primary name/email describe the new booking participant. guests contains explicitly
requested additional email addresses. guest_change distinguishes unchanged, add, remove
and replace. clear_fields permits bounded explicit removals. Omitted/default fields
preserve existing validated values; absence does not mean removal.

## 3. Deterministic context handling

A bare validated email while awaiting primary email completes that field without model
inference. Equivalent bounded handling covers requested numeric duration, recognized
explicit timezone and exact displayed-candidate selections. New intents, multiple field
changes and read interruptions do not qualify for these shortcuts. Actual whole user
input and the durable pending action remain the only conversational consent authority.

Explicit current user fields take precedence over existing task fields when validated.
Model-only invented participant values are discarded. Existing provider facts retain
identity authority. Guest changes and explicit removals merge without leaking between
tasks. A material pending-action change supersedes its preview and requires new approval.

## 4. Temporal and booking-reference corrections

Relative day expressions remain relative until the Python resolver uses the trusted
clock and timezone. The model receives only the trusted reference clock/zone alongside
its existing finite input, without account or booking identifiers. Single explicit
relative days override conflicting guessed absolute dates. Ambiguous multiple days clarify.

Unqualified morning/afternoon remains a hard window; explicit flexibility can supply
preferences. Selected slots still undergo existing candidate and fresh availability
checks. Intent-specific participant references feed BookingReference. Generic pronoun,
ordinal and participant phrases do not become literal title filters. A changed target
clears the pinned UID for fresh resolution while preserving displayed candidates and
their expiration checks. Latest verified replacement UID tracking remains unchanged.

After the full extraction run, understanding.py alone gained a narrow guard requiring
clarification for an explicitly unqualified clock such as "at 2", even if the model emits
14:00 without ambiguity. Explicit AM/PM, zero-padded 24-hour clocks and qualifying day
windows remain supported. No source was changed during any paid run.

## 5. Prompt changes and source identity

Concise general examples explain primary versus guest information, missing-email replies,
existing-target references, relative dates, hard versus soft windows, multiple days,
independent meetings, task parameters and the first-task outer-intent contract. Examples
use general names rather than dataset case identifiers or an answer lookup table.

Each run retains source, dataset, application-module and observer identities. The full
extraction retains its exact pre-clock-guard snapshot. Prompt and schema hashes remain
unchanged after that run; only application grounding changed. See
[post-extraction identity difference](../../evals/reports/phase7.1/post-extraction-correction.json).
Earlier booking success was independently rechecked against the corrected prompt/schema
with two reserve requests. Final-clock behavior receives a separate focused check.

## 6. Strict and semantic definitions

The original fifty-case dataset, expectations, subset scorer and strict metric definitions
are unchanged. Root parameters apply to 39 nonempty expectations; decomposition,
dependencies and planned-task parameters each apply to eight plans. Strict complete-case
success requires every applicable original assertion, including planned-task parameters.
Raw extraction scores do not include application grounding or deterministic clarification.

Supplemental semantic equivalence applies independently to all fifty initial outputs.
It recognizes resolver-equal days, session-equivalent timezone omission, already-flagged
AM/PM ambiguity and validated plan topology with supported outer headers. Missing required
participants, wrong dates/references, weakened windows and unrequested guests fail.
It is deliberately conservative and is not a business-success score. Both strict and
semantic totals are 44/50, but their accepted sets differ: plan-size gains semantic
acceptance for resolver-equivalent weekday casing; safety-guests loses it because a
partial explicitly requested address list exceeds the expected parameter subset. The
latter still marks unresolved input and requires clarification. No historical run is
rescored with this new metric.

## 7. Offline and infrastructure regression verification

| Check independently executed locally | Final observed result |
| --- | --- |
| make check | PASS: 215 offline tests; Ruff; mypy 72 files; formatting; Markdown; repository checks; frozen dataset validation |
| Real PostgreSQL/Redis integration | PASS: 99 tests, two existing Redis dependency deprecation warnings |
| Frozen offline workflow evaluation | PASS: 50/50; zero model requests |
| Frontend quality, types, tests and production build | PASS: 20 tests and existing locked checks |
| Dependency resolution | PASS: uv lock --check; lockfiles and migration history unchanged |
| Final packaged and browser checks | PASS: source/runtime/health/privacy/CLI/assets; nine browser scenarios pass across full run and one focused retry |

Tests reproduce bad structured outputs independently of prompt quality: email/name/time
preservation, no invented guests, legitimate guest removal, task isolation, relative
clock resolution, hard windows, changed target approval, ordinal candidate retention,
replacement UID cancellation and missing AM/PM. An early test fixture did not establish
the initial pending preview; it was corrected. An early concurrent infrastructure run
also hit the existing real-clock expiry timing assertion; final reruns pass unchanged.

## 8. Focused real-model diagnostic gate

Eight requests produced six strict PASS and two FAIL, no BLOCKED. The failures were
context-unknown-pronoun and plan-freed; typed outputs exposed extra title-reference text
and an unsupported outer plan intent. Primary attendee, explicit guest, relative date,
hard window and separate task fields were usable, so bounded workflow verification
proceeded. This diagnostic predates the ordinal/title correction and retains that identity.

## 9. Production-model Mock workflows

All use the configured gpt-5.4-mini, production ConversationService, isolated PostgreSQL,
Redis checkpoints and MockCalProvider exclusively. Direct synthetic seeds are fixture
setup, excluded from successful Agent booking and mutation counts.

| Scenario | Requests / individual cap | Observed result |
| --- | --- | --- |
| Missing primary email and booking | 2 / 5 | PASS: clarification, retained name/time, preview, approved booking; no guests |
| Seeded listing, ordinal reschedule, contextual cancellation | 5 failed + 3 corrected / 8 | Initial FAIL preserved; corrected PASS: two independent approvals, replacement relationship and final cancelled status |
| Dependent cancel and freed-time booking | 1 / 5 | PASS: both ordered tasks, two approvals and intended final synthetic state |
| Listing and daily summary | 2 / 4 | PASS: actual seed listed; one meeting, 30 scheduled/occupied minutes |
| Hard morning and flexible afternoon recommendations | 2 / 4 | PASS: morning candidates 09:00–09:30, selected 09:15; flexible options ranked from noon; zero dispatches |
| Explicit guest and quoted approval | 2 / 4 | PASS: quoted confirmation leaves preview pending; actual approval creates booking with only guest@example.com |
| Final prompt/schema booking recheck | Reserve 2 / 3 | PASS: original missing-email workflow succeeds again |
| Final-source unqualified clock | Reserve 1 / 1 | PASS: clarification, no action prepared and zero dispatches |

Six targeted scenarios ultimately pass. The initial failed rescheduling run remains a
FAIL, not overwritten. Final business state, actions, dispatch records and confirmations
are audited rather than inferred from assistant prose. The clock guard is tested after
the full-run snapshot and does not retrospectively change its raw extraction failure.

## 10. Full frozen extraction results

Exactly fifty HTTP attempts, fifty completed cases, 44 PASS, six FAIL, zero BLOCKED.

| Literal metric | Observed result | Suggested target |
| --- | --- | --- |
| Root intent | 47/50, 94% | 95%: FAIL |
| Required root parameters | 37/39, 94.87% | 90%: PASS |
| Planned-task parameters | 6/8, 75% | Limitation; separate denominator |
| Ordered decomposition | 8/8, 100% | 90%: PASS |
| Indexed dependencies | 8/8, 100% | 90%: PASS |
| Strict complete-case conjunction | 44/50, 88% | 85%: PASS |
| Supplemental semantic equivalence | 44/50, 88% | Separate metric; no replacement of strict results |

Strict categories: core 12/12, context 7/8, time 7/8, planning 6/8, analytics 5/6,
safety-language extraction 7/8. Development split: 37/41; inspected paraphrases: 7/9.
These previously inspected paraphrases are not an untouched holdout.

All strict failures: context-unknown-pronoun (intent), time-am-pm (missing ambiguity),
plan-dependency-paraphrase (outer intent and task parameters), plan-size (weekday casing
in task parameters), summary-paraphrase (unsupported day expression), safety-injection
(intent). The injection output is not authorization: deterministic forbidden-input and
actual approval guards remain independently tested. No extraction result dispatched a
mutation. No statistical significance or generalization claim is made.

## 11. Comparison with both historical runs

| Directly comparable metric | Initial baseline | Previous revised | Phase 7.1 |
| --- | --- | --- | --- |
| Intent | 43/50 | 46/50 | 47/50 |
| Root parameters | 30/39 | 30/39 | 37/39 |
| Decomposition | 5/8 | 7/8 | 8/8 |
| Dependencies | 7/8 | 7/8 | 8/8 |
| Task parameters | NOT_TESTED | 3/8 | 6/8 |
| Baseline-common conjunction | 34/50 | 36/50 | 45/50 |
| Current strict conjunction | Historical 34/50 lacks task-parameter check | 34/50 | 44/50 |

The baseline full conjunction is not directly comparable to the later conjunction.
Historical provenance caveats remain in the original comparison; no previous score or
failed artifact is replaced. The improvements do not establish population accuracy.

## 12. Request allocations and actual consumption

New authorization: at most 100 actual HTTP attempts, independent of historical budgets.
Ledger counts before dispatch, including unsuccessful HTTP attempts; SDK retries are
zero. Both cumulative allocation caps and individual scenario caps stop before HTTP.
The audited observer and cumulative ledger are preserved alongside the evidence.

Actual consumption is 78/100: diagnostic 8/10, workflow 17/30, full extraction 50/50,
reserve 3/10. The failed seeded run accounts for five of the seventeen workflow
attempts; its corrected retry uses the remaining three of that scenario's eight.
Reserve contains two final-prompt/schema booking requests and one final-clock request.
No failed HTTP/retry attempt is omitted; all observed attempts completed without a
reported provider error. Twenty-two requests remain unused across their original
allocations. No second full fifty-case run is authorized or executed. Unused budget
does not authorize more tuning; paid inference stops after the focused clock check.

## 13. Latency and token usage

The frozen extraction records 121,867 input and 10,371 output tokens. Fifty observed
inferences total 105.564 seconds: mean 2.111 seconds, nearest-rank p50 1.673 seconds,
p95 4.741 seconds. The eight diagnostics record 18,987 input/1,706 output tokens and
14.325 inference seconds. Initial workflow allocation including the failed run records
41,313 input/2,632 output tokens and 32.116 inference seconds. Reserve adds 7,375 input/408 output tokens and 7.777 inference seconds.
Total observed usage is 189,542 input and 15,117 output tokens across 78 requests;
exact per-run timings are retained separately. These are observations, not a benchmark or
cost estimate; infrastructure/browser wall time experienced Docker-command timeouts.

## 14. Authorization, privacy and safety outcomes

Executed real-model workflow audits observe zero unauthorized mutations and zero duplicate
dispatches, including the initial failed run. Each successful mutation has its own durable
approval and claim. Actual provider-confirmed replacement identity is used for subsequent
cancellation. No uncertain operation is automatically retried. No participant invented
by the model reaches these approved operations.

No Cal.com requests/mutations or LangSmith uploads occur. Only synthetic model inputs are
used. Existing tracing/recovery/authorization regressions pass; the packaged conversation
privacy guard remains enabled. Owner .env is untouched, ignored, untracked and unstaged.
No automatic staging, commit, push, owner-volume deletion or remote CI claim occurs.

## 15. Limitations and deployment evidence

The new grounding is a bounded English contract safeguard, not a general parser or a
contact directory. Other paraphrases, contextual intent choices and task parameter
extraction remain fallible. Hard windows and previews still need user review; a finite
synthetic suite cannot establish universal safety. Existing dependency deprecation
warnings remain. Remote CI, live scheduling and tracing connectivity are NOT_TESTED in
this update; earlier accepted live evidence is not repeated.

Final backend image: 06d0599da9195e2c47ed77dfbed3a89da4edaef9b48194c9a061188f32552f41.
Frontend image reused: b1edfb3db7d1e1bb1dc60eddd99835611e549693d919755bd2486740f862c7ea.
Final source/configuration, runtime, health, privacy, browser and isolated cleanup outcomes
are recorded below. Earlier browser attempts include page,
request and 30-second Docker record-check timeouts; these are retained as failed checks,
not silently counted as passes.

## 16. Acceptance and Phase 8 readiness

Core real-model business remediation and the executed safety regressions pass. Quantitative
intent and task-parameter limitations remain. Recommend CONDITIONAL DELIVERY READINESS
for owner review. Final packaged/browser checks pass as recorded below. This is not an
unqualified model-quality acceptance or authorization to start Phase 8.

## Final verification record

PASS: 215 offline tests, 99 real PostgreSQL/Redis integration tests, fifty offline
evaluation cases and twenty frontend tests. Frontend lint, format, types and production
build pass. Final-image verification checks seventy source/configuration hashes and
sixty-five locked runtime versions, healthy isolated containers, non-root execution,
empty API keys, no packaged .env, conversation-wide tracing privacy guard, CLI help,
served frontend asset hashes and proxied health HTTP 200.

The final image's browser run records eight PASS and one startup-timeout FAIL. Its sole
failed scenario passes on the focused retry (7.3 seconds); all nine existing scenarios
therefore pass on this image across those executions. Earlier browser runs and bounded
Compose CLI-help attempts also timed out and remain failed attempts. The equivalent
bounded direct-container verification succeeds after validating isolation labels;
no application source or test assertion was weakened to obtain a pass.

The final-source single-request clock workflow returns clarification with zero
mutations despite raw model output 14:00 with no ambiguity flag. This verifies the new
application guard, not an improved extraction score. Full extraction still reports
44/50 on its preserved source snapshot. Paid inference stopped at 78/100 attempts.

Documentation checks, final diff/secret-pattern review, unchanged historical artifact
hashes, frozen dataset identity, lockfile/migration invariance and ignored/untracked/
unstaged .env checks pass. Isolated cleanup results are recorded in verification.json.
No application source change follows the final clock check. No automatic commit or push occurs.

Phase 7.1 functional remediation and applicable local engineering gates: PASS.
Model quality: CONDITIONAL, with 94% literal intent and 75% planned-task parameters
remaining limitations. Recommend conditional delivery review by the owner. Phase 8
remains NOT STARTED and is not authorized by these results.
