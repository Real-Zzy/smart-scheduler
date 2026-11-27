# Phase 3 Completion Report

Date: 2026-11-26, America/New_York. Scope: core conversational scheduling.
**Full Phase 3 acceptance: PASS — ACCEPTED.** After the owner's Docker Desktop
restart, bounded Engine and container checks succeeded. The existing final image
matched current packaged source and locked runtime package versions; no rebuild
was needed. Its complete Mock CLI lifecycle, replacement UID tracking, exactly
three independent approval/dispatch events, runtime tracing privacy guard and
isolated cleanup passed. All 174 offline tests passed again. The prior 52 real
infrastructure tests and live OpenAI diagnostics are retained as historical results,
not claimed newly executed. Earlier Docker failures remain documented below.
Phase 4 is ready for separate authorization and has not started. No live model
request or real scheduling mutation was executed during final acceptance.

## 1. Executive Summary

Added a shared ConversationService, typed language-understanding boundary, production
OpenAI and deterministic mock providers, bounded LangGraph workflows, structured
responses, calendar/entity resolution and a terminal CLI. Scheduling facts and
writes reuse Phase 2; PostgreSQL remains authoritative for consent and claims.
The actual configured gpt-5.4-mini passed strict structured extraction and native
tool calling. Implementation, offline, infrastructure and live evidence are separate.

## 2. Initial Repository and Environment Status

The repository was clean after accepted Phase 2. Read AGENTS, README, canonical
architecture, requirements/roadmap, prior reports, API records, eight ADRs and the
actual configuration, repositories, state machine, service interfaces, resource
lifecycle, Docker and CI definitions. Baseline make check exited 0: 128 offline
tests, mypy 37 files, lint/format/Markdown/repository checks. Python remains 3.13.9;
existing dedicated PostgreSQL/Redis services became healthy for isolated tests.
The prior sixteen canonical diagrams and frozen migration history are preserved.

## 3. Files Created and Modified

| Area | Files |
| --- | --- |
| New contracts | backend/app/schemas/agent.py |
| New Agent helpers | backend/app/agent/{approval,time,tools}.py |
| New model adapters | backend/app/integrations/llm/{provider,live,mock}.py |
| Shared service | backend/app/services/conversation.py |
| Terminal/diagnostic | scripts/chat_cli.py; scripts/verify_openai.py |
| Unit tests | backend/tests/unit/agent/{test_understanding,test_live_provider}.py |
| Real integration tests | backend/tests/integration/test_conversation.py |
| Runtime/build/config | backend/app/core/resources.py; backend/Dockerfile; Makefile; .env.example |
| Dependencies | pyproject.toml; uv.lock |
| Documentation | README, AGENTS, architecture/status, requirements, roadmap, tooling, Agent implementation and this report |

No existing scheduling interface, mutation policy, database model or migration was
changed. No public chat/confirmation API, frontend or SSE transport was added.

## 4. Dependency Changes and Compatibility

Executed UV_CACHE_DIR=/private/tmp/calpilot-uv-cache uv add 'langchain>=1,<2'
'langchain-openai>=1,<2', exit 0. Six packages were added, none of the existing
packages were upgraded: langchain 1.5.2, langchain-openai 1.8.5, openai 3.60.0,
jiter 0.19.0, regex 2026.11.25 and tiktoken 0.14.0. LangGraph 1.2.24,
langchain-core 1.8.5 and checkpoint infrastructure are preserved. One root manifest
and lock remain; offline uv lock --check resolved 98 packages with exit 0.

Official current LangChain and OpenAI references were checked; links are in the
[implementation document](../architecture/agent-implementation.md). No unsupported
sampling parameter is sent. No separate dependency store or infrastructure upgrade.

## 5. OpenAI Provider Implementation

PASS: shared async ChatOpenAI client, explicit timeouts, one bounded SDK retry,
strict Pydantic native function calling and separate JSON-schema diagnostic. Model
selection comes from OPENAI_MODEL, without fallback. gpt-5.4-mini uses documented
reasoning_effort=none; other model names omit it. Root SDK and HTTP resources close
through the existing lifecycle. Only current user text and active workflow name
are sent, with tracing disabled, correlation and returned usage/latency retained.
Sanitized codes distinguish rate limit, timeout and malformed/refused output.

## 6. Mock LLM Provider

PASS: deterministic phrase extraction uses the same typed result and downstream
workflow as Live Mode, without an HTTP client or provider keys. Documented examples
cover all four operations, information follow-ups, number/ordinal selection, explicit
approval/rejection and supported modifications. It is not general-purpose language
understanding and does not establish production model accuracy. No silent fallback.

## 7. Agent State and LangGraph Topology

PASS: the shared service admits/persists the turn, obtains typed interpretation and
routes bounded graphs. The write graph is workflow → await_approval →
execute_authorized, with END for clarification/reads that do not prepare a write.
Preparation saves before the official interrupt. Read interruptions use an isolated
single-node list_bookings graph. Actual topology, including service-level extraction
and consent, is diagrammed in the implementation document rather than overstated
as a free-running model/tool loop. Recursion limits are 8 (write) and 4 (read).

State includes scoped identities, extraction, validated active parameters, candidate
references/expiry, selected target, pending payload identity, latest verified booking,
response/status and step budget. PostgreSQL context is reloaded on execution;
checkpoint content alone cannot authorize writes. No custom or production in-memory
checkpointer was introduced.

## 8. Intent and Structured Parameter Extraction

PASS: finite intents include the four scheduling operations plus selection,
information, confirmation, rejection, modification, help and unsupported requests.
Typed extraction represents missing and ambiguous values explicitly. There is no
model field for authoritative action/session/booking IDs or operation outcomes.
Multiple unrelated operations ask which should be handled first. Parameters are
merged deterministically with stale relative-time and ambiguity handling.

## 9. Natural-Language Time Resolution

PASS: structured dates, weekdays, weeks, morning/afternoon, explicit/after/range
times and relative offsets resolve in Python with an injectable clock. Monday week
boundaries and weekday rules are documented. Writes require future actual slots;
yesterday is valid for reads. Missing AM/PM and DST ambiguous/nonexistent local
times ask for clarification. Aware UTC is internal; selected-timezone labels and
offsets are displayed by CLI. No availability is inferred from parsed language.

## 10. Contextual Entity Resolution

PASS: verified title/attendee/date/time filtering, stable most-recent ordinal
candidates, five-minute candidate expiry and pronoun/latest references. Zero matches
are distinguished from complete proof of a free calendar. Ambiguous targets require
selection, and selected bookings/slots are refreshed. No LLM UID is trusted.
Uncertain operation results clear active references rather than guessing a booking.

## 11. Scheduling Tool Integration

PASS: native structured function calling selects a finite scheduling intent and
typed arguments. Python validates and invokes account/catalog, availability,
booking listing/detail and immutable action preparation through existing services.
This is model-selected high-level request routing, followed by deterministic finite
tool dispatch; it is not arbitrary tool execution. No Cal.com client, SQL, shell,
URL or raw scheduling mutation method is exposed as a model tool.

## 12. Four Core Conversational Workflows

PASS in real-service/mock-provider tests: multi-turn booking with missing attendee,
actual chronological slot selection and preview; list without approval preserving
partial-result semantics; ambiguous cancellation selection; contextual rescheduling
with fresh slots and replacement UID; separate approval for every write. Listing
reports Cal.com bookings rather than all external calendar events. Read interruption
preserves the original task. Another independent write must wait or supersede it.

## 13. Human-in-the-loop and Authorization

PASS: exact whole actual user input approves the one applicable unexpired durable
action. Model confirmation, quoted/hypothetical approvals, titles and ambiguous yes
cannot authorize it. The service uses existing ActionRepository.confirm and Phase 2
execution; ownership, mode, immutable payload/hash, expiry, committed claim, fresh
facts, attempt records and UNKNOWN are retained. PostgreSQL remains the authority.

Preparation and interrupt are different nodes. Resume reloads task state and compares
pending identity before execution. Repeated requests/resumes cannot reclaim an
executed action. Rejection records REJECTED; modifications SUPERSEDED and prepare a
fresh preview. Expired actions do not extend lifetime. No background reconciliation.

## 14. Conversation Persistence and Recovery

PASS: existing messages hold user/assistant text and structured response metadata;
existing task parameters hold active conversation context. No migration is needed.
Short session-row locking serializes request admission, including durable request-ID
deduplication. Transactions close before inference, scheduling IO or waiting input.
The official saver stores isolated checkpoints. New service instances restore
normal paused tasks and pending action graphs. Missing/stale checkpoints fail closed.
A crashed processing turn requires manual review and is never automatically replayed.

## 15. Replacement UID Verification

PASS in automated conversation integration: book → approve → reschedule → approve →
receive linked replacement UID → user says Actually, cancel it → cancellation
prepares against replacement → independent approval → cancelled. Previous UID is
retained historically; old candidates are invalidated. An explicit structured
rescheduling_succeeded event is emitted. Phase 2 owner-supplied live evidence remains
historical; Phase 3 did not rerun live calendar mutations.

## 16. Prompt Security

PASS: untrusted text is data. The prompt defines finite scheduling capabilities,
missing-value clarification, English responses, no invented facts and no consent
authority. Model schemas exclude authoritative identities. Python checks actual
raw-turn consent; provider text never enters the model prompt. Secrets, arbitrary
HTTP/code and bypass-confirmation requests are refused. Safety relies on typed
boundaries and durable guards, not only the prompt. Prompt and graph-state tracing are disabled even when environment tracing is enabled;
a dedicated regression verifies the conversation-wide guard.

## 17. Interactive CLI

Implemented scripts/chat_cli.py, packaged in the backend image. make chat and
make chat ARGS='--session SESSION_UUID' use the shared service and saved session zone.
The terminal identifies mode/session, displays selected-timezone meetings, attendees,
slots and material previews, supports confirmation/rejection/modification and exits
without deleting the session. No CLI-specific scheduling or authorization workflow.
PASS on the earlier image
sha256:4a8be9bc467efd72d1930025d1c3fa314bc007c17f31ab421e3ef28b74c1f512:
python3 /private/tmp/calpilot-phase3-cli-smoke.py exited 0. It invoked the packaged chat_cli.py with synthetic input in an isolated
Mock Mode Compose project, asserted three independent confirmation turns and three
successful actions, the structured rescheduling_succeeded event and final cancelled
provider status. Listing was included. --help also passed. No private transcript or
session identity is committed. An initial 30-second cold --help probe timed out;
after releasing disposable integration services, the bounded 120-second probe and
180-second lifecycle harness passed. This is not a performance benchmark.

## 18. Automated Test Results

Baseline: UV_CACHE_DIR=/private/tmp/calpilot-uv-cache make check, exit 0, 128 tests.
Interim full aggregate: the same command, exit 0, 170 tests in 11.46s, mypy 47 files,
Ruff/Markdown/repository checks and formatting 64 files. Original 128 tests passed.
Implementation-stage final aggregate: 174 tests passed in 5.29s, exit 0, with mypy 47 files,
Ruff, Markdown, repository/security checks and formatting 64 files all passing.
The original 128 tests remain, with 46 new Agent cases.

New tests cover typed mocked OpenAI requests, versions/configuration, no sampling,
usage and client closure; 401/404/429/500, timeout, refusal/invalid output; mock
intents, missing/multiple inputs, safe approval phrases, injection restrictions,
calendar/weekday/week/relative/timezone/DST rules and entity expiry.
No fabricated coverage percentage, accuracy metric or performance improvement.

## 19. Real PostgreSQL and Redis Integration Results

Interim full suite: UV_CACHE_DIR=/private/tmp/calpilot-uv-cache make test-integration,
exit 0, 48 tests passed in 69.59s. All original 35 preserved; 13 new graph/conversation
cases passed. Dedicated PostgreSQL/Redis services and owned unique temporary
databases are used, never the owner database. All scheduling is mocked.

Coverage includes full replacement lifecycle, missing-information interruption,
restart, messages, ordinal selection, rejected/expired/superseded actions, duplicate
turn/confirmation concurrency, model/quoted consent, injection, stale checkpoint,
cross-session/mode, UNKNOWN no retry and fresh conflict without dispatch.
Implementation-stage final functional suite exited 0: 52 passed in 79.55s, no skips.
This result is retained historically; the unchanged suite was not rerun during the
Docker follow-up because the Engine prerequisite remained unavailable. All original
35 tests remain, with 17 new conversation safety cases. Two existing upstream
AsyncRedisSaver deprecation warnings remain non-blocking.

## 20. Live OpenAI Verification Results

PASS: explicitly executed UV_CACHE_DIR=/private/tmp/calpilot-uv-cache make verify-openai,
exit 0. Actual configured model: gpt-5.4-mini. Synthetic JSON-schema inference was
VERIFIED (2.647s; input 896/output 95/total 991 tokens). Synthetic native function
calling was VERIFIED (1.557s; input 780/output 100/total 880 tokens). These are actual
observed metadata for these requests, not benchmarks or broader accuracy claims.
No real attendee/account data was sent, no Cal.com request occurred and no key was
printed. After the final schema expansion, the same diagnostic command again exited 0:
JSON-schema VERIFIED in 2.348s (972 input / 103 output / 1075 total tokens); native
function calling VERIFIED in 1.773s (831 input / 108 output / 939 total tokens).
No further model call was needed for subsequent mock-parser/logging fixes.

## 21. Docker and CI Status

PASS for local build: make build exited 0 with the locked dependencies and packaged
chat/diagnostic utilities. Isolated acceptance stack uses synthetic configuration,
a separate Compose project/volumes and loopback port; it never loads owner .env.
Previously built final image (historical identity):
sha256:266bf08f5f7fdb5c2fa5c24a4356085cdba881c4c1aa3aca98ab60f7fd174f78.
The earlier blocked follow-up could not inspect or compare this image. The final
owner-restarted Engine verification below subsequently confirmed this exact digest
and its match to all 47 current packaged source/config files and 65 locked runtime
package versions.
Earlier-image observations: all three isolated containers were healthy, both
health routes returned 200, the full packaged Mock lifecycle passed, UID 10001 and
absence of /app/.env were verified. That project was stopped without deleting its
volumes. The latest image includes the final conversation-wide tracing guard.
During the earlier restart attempt, the Docker Engine container/version API returned HTTP
500 or timed out, including with API 1.44. Independent application readiness still
returned HTTP 200. At that time the latest packaged CLI recheck was BLOCKED; the earlier
CLI success was not relabeled as a run of this final image. The final successful
verification below closes that gate with a new actual run of the final image. No owner configuration
or volumes were used. Dedicated integration services were successfully stopped;
at that earlier stage, the final acceptance project could have remained running
until Engine access was restored.
A bounded cleanup attempt for only that project also timed out after 20 seconds;
no owner services or persistent volumes were removed by that attempt. Three existing CI jobs
remain; automatic test discovery includes nested Agent unit/integration tests.
No paid inference or live scheduling mutation is invoked by default checks/CI.
Remote CI execution and visual diagram rendering remain NOT_TESTED.

## 22. Security Verification

Owner .env is preserved; only the explicit synthetic model diagnostic reads its
configured OpenAI key internally. Nothing is printed or committed. Checkpoint and
model inputs contain no credentials or raw account responses. Ordinary previews
omit internal action/hash/account identities; sessions are printed privately for
resume. No actual live scheduling mutation or hidden cleanup was performed.
Model response data cannot authorize writes. No commit, push or publication.

## 23. Architecture Deviations

None. Deterministic orchestration, a single understanding provider and bounded
LangGraph workflows follow the approved modular monolith. Existing tables,
resources, saver, scheduling services and authoritative claims are reused. Typed
native high-level tool routing is explicitly distinguished from a free tool loop.
Six implementation diagrams supplement and preserve the sixteen canonical ones.

## 24. Known Issues and Blockers

Mock language has a documented finite phrase subset and is not general-purpose.
Advanced field-language extraction, formal evaluation, full history summarization,
automatic processing-turn recovery and UNKNOWN reconciliation are deferred. A
crashed in-progress turn or lost pending checkpoint requires manual review rather
than unsafe replay. No broad language-quality/notification/permission guarantee is
claimed from synthetic tests. The first packaged CLI test exposed a mock-parser bug where in UTC caused the
meeting duration to be mistaken for a relative offset. Explicit relative syntax
now prevents it; a dedicated unit regression passes. An early expiry test attempted
to change an immutable expiry and was corrected to advance the injected clock.
A new test import/signature issue was fixed before the final passing suites.
Historical blocker: Docker Engine API version/container requests returned HTTP
500 or timed out, despite an application readiness HTTP 200 at that earlier time. A compatible API-version check
also failed, so the problem was not resolved by negotiation override. Host disk
had approximately 9.4 GiB available. No global Docker restart or owner-container
changes were performed. The owner has been asked to restart Docker Desktop; retry
the final-image packaged CLI and stop the acceptance project afterward. This does
not erase the earlier successful build/CLI, local tests or live model evidence.

Earlier follow-up blocker: the single bounded Engine version probe timed out after
20 seconds. No new Engine version, image inspection, container health or CLI result
was obtained. Compose availability alone did not resolve the prerequisite. The host
had approximately 10 GiB available; this does not diagnose the Engine failure. No
application defect was established and no speculative source/dependency change or
Docker restart/reset was performed.

Resolution: the owner later restarted Docker Desktop. The final run below verified
responsive Engine/container APIs, the unchanged image/source, full packaged Mock
lifecycle and privacy guard. Cleanup succeeded with volumes retained. No current
Phase 3 acceptance blocker remains; finite mock language and manual interrupted-turn
recovery remain documented limits for future work.

## 25. Acceptance Criteria Matrix

| Criterion | Status | Evidence |
| --- | --- | --- |
| Configurable live OpenAI and typed extraction | PASS | Mocked HTTP tests and actual synthetic diagnostic |
| Native tool calling | PASS | Strict finite schema; actual configured model accepted |
| Deterministic mock/no external keys | PASS | Same graphs/services, no live transport initialized |
| Calendar/timezone ambiguity handling | PASS | Frozen-clock and DST tests; Python resolution |
| Missing information and entity clarification | PASS | Typed missing values, real-service conversations |
| Four conversational operations | PASS | Shared service lifecycle and listing tests |
| Latest replacement UID | PASS | Book/move/cancel-it regression |
| Read interruption and task recovery | PASS | New service instance and separate read graph |
| Consent isolated from model output | PASS | Exact actual user turn plus existing PostgreSQL confirm |
| Reject/modify/expire/duplicate safety | PASS | Real action states and repeat-request tests |
| Fresh validation and UNKNOWN | PASS | Phase 2 boundary plus conversation regression tests |
| Message/task/checkpoint persistence | PASS | PostgreSQL records and official Redis saver tests |
| Session and mode isolation | PASS | Durable owner checks and isolated threads |
| No unrestricted or raw mutation tools | PASS | Finite schemas and deterministic authorized executor |
| Earlier packaged Mock CLI | PASS | Actual shared-service lifecycle; three approvals and final cancelled on the prior image |
| Latest image identity/source match | PASS | Exact recorded image digest; all 47 packaged file hashes and 65 installed runtime package versions match current source/lock |
| Latest image packaged CLI recheck | PASS | New final-image three-instance/resume lifecycle, clarification, slot 2, three approvals, replacement-UID cancellation and final cancelled |
| Conversation-wide tracing regression | PASS | Fresh host regression: 1 passed in 0.78s; equivalent runtime guard check in final image passed |
| Existing and new aggregate checks | PASS | Fresh 174 offline tests in 5.02s; prior 52 infrastructure tests explicitly historical |
| Isolated acceptance cleanup | PASS | Three containers removed; both persistent volumes retained |
| Locked Docker build | PASS | Actual local build; final packaging check below |
| No real calendar mutations in Phase 3 | PASS | Only mocked scheduling and synthetic model diagnostic |
| Remote CI / visual diagrams | NOT_TESTED | No remote run or visual rendering claimed |
| Full Phase 3 acceptance | PASS | All mandatory final-image, lifecycle, privacy, quality and cleanup checks passed |

## 26. Phase 4 Readiness

PASS: Phase 3 is accepted and ready for separately authorized Phase 4 planning.
Do not start Phase 4 automatically. Future reliability work must retain existing
consent and PostgreSQL execution authority, latest-UID semantics and fail-closed
UNKNOWN/processing behavior. Frontend and public transport remain out of scope.

## 27. Recommended Manual Actions

No Phase 3 recovery action remains: final-image verification and isolated cleanup
succeeded. Use APP_MODE=mock make up and APP_MODE=mock make chat for a future mock
demo, and --session to resume. Any future live calendar experiment requires its
own explicit approval. Do not repeat paid OpenAI diagnostics or live Cal.com
mutations merely because Docker was restored. No automatic commit/push or Phase 4
implementation is authorized. Remote CI and diagram visual rendering remain
NOT_TESTED; those outcomes cannot be inferred from local verification.

Historical implementation evidence summary (not follow-up executions):

| Command / check | Exit | Actual result |
| --- | --- | --- |
| UV_CACHE_DIR=/private/tmp/calpilot-uv-cache make check | 0 | 174 tests in 5.29s; strict mypy 47 files; lint, Markdown, repository checks and formatting 64 files pass |
| UV_CACHE_DIR=/private/tmp/calpilot-uv-cache make test-integration | 0 | 52 tests in 79.55s; original 35 retained; two existing upstream warnings; no skips |
| UV_CACHE_DIR=/private/tmp/calpilot-uv-cache make verify-openai | 0 | Final strict JSON schema and native tool calling verified with configured gpt-5.4-mini; synthetic input only |
| UV_CACHE_DIR=/private/tmp/calpilot-uv-cache uv lock --check --offline | 0 | 98 packages; lock consistent |
| make build | 0 | Final image built; digest in section 21 |
| python3 /private/tmp/calpilot-phase3-stack.py up (earlier image) | 0 | Separate synthetic acceptance stack healthy |
| python3 /private/tmp/calpilot-phase3-stack.py up (final privacy image) | 1 | Docker Engine API HTTP 500 while waiting; independent app readiness later returned 200 |
| python3 /private/tmp/calpilot-phase3-cli-smoke.py (earlier image) | 0 | Full Mock lifecycle and final cancelled; both health routes 200; non-root/no packaged .env |
| Direct final-image CLI probe with DOCKER_API_VERSION=1.44 | 1 | Container inspection API returned HTTP 500; no CLI workflow executed |
| make integration-down | 0 | Only disposable test services removed |
| git check-ignore .env | 0 | .env ignored |
| git ls-files -- .env | 0 | Empty: .env untracked |
| git diff --cached --name-only -- .env | 0 | Empty: .env unstaged |
| git diff --check | 0 | No whitespace errors |

The temporary acceptance helpers are local-only harnesses, not new repository
scripts or dependencies. Source and documentation diff review found no unrelated
changes or private live identifiers. Frozen migrations, existing Cal.com adapters,
MutationExecutionService, the Phase 2 smoke utility and CI definitions remain
unchanged. No credentials, raw private prompts, live booking IDs or attendee data
were added to documentation. No commit or push was performed. Remote CI and visual
diagram rendering remain NOT_TESTED and are not Phase 3 local acceptance evidence.

### Earlier blocked Docker verification follow-up

No application source, dependency, migration, Compose configuration or existing
acceptance harness was changed during this follow-up. The owner attempted to
restore Docker Desktop, but recovery was not assumed. Inspected current instructions,
README/report, Git status, Compose/override, temporary acceptance harnesses,
Dockerfile, conversation-wide tracing scope and the existing privacy regression.
Legitimate uncommitted Phase 3 changes were preserved.

#### Docker Engine and Compose

A Python subprocess wrapper bounded each command to 20 seconds. The wrapper itself
exited 0, reporting the Engine timeout and Compose result separately. The Engine
command did not complete or provide an exit code; it was terminated at the deadline.
It was not retried. Container-dependent verification was stopped as requested.

| Actual command / check | Exit or outcome | Observed result |
| --- | --- | --- |
| docker version --format '{{.Server.Version}}' (20-second subprocess bound) | TIMEOUT; no completed command exit code | Engine responsiveness and current server version not established |
| docker compose version | 0 | Docker Compose v5.5.0; client availability only |
| df -h / | 0 | Approximately 10 GiB available on the host volume |

#### Image, packaged lifecycle and cleanup

BLOCKED: no local image inspection, source hash comparison, container inspection,
health probe or packaged CLI lifecycle was executed during this follow-up. The
expected historical image digest is recorded in section 21; its current local
presence and relation to source remain unverified. No rebuild was attempted.
The existing CLI harness was inspected; its prior simple full-information sequence
is not relabeled as the newly requested missing-attendee/slot-selection and durable
replacement-UID acceptance scenario. Those final-image checks still need execution
once Docker is responsive.

No acceptance containers were created, started or stopped in this follow-up. The
prior isolated project's state could not be inspected; cleanup is BLOCKED, not
claimed successful. No unrelated owner containers/images/volumes were changed and
no global Docker cleanup, restart, force-kill or configuration reset was attempted.

#### Privacy and quality

| Actual command / check | Exit | Newly observed result |
| --- | --- | --- |
| UV_CACHE_DIR=/private/tmp/calpilot-uv-cache make check | 0 | 174 tests passed in 5.36s; strict mypy 47 files, Ruff, formatting 64 files, Markdown and repository checks passed |
| UV_CACHE_DIR=/private/tmp/calpilot-uv-cache uv run --locked pytest backend/tests/unit/agent/test_understanding.py::test_conversation_disables_environment_enabled_private_tracing -q | 0 | 1 passed in 1.34s; simulated environment tracing is suppressed inside the conversation guard |
| git check-ignore .env | 0 | .env remains ignored |
| git ls-files -- .env | 0 | Empty output: .env remains untracked |
| git diff --cached --name-only -- .env | 0 | Empty output: .env remains unstaged |
| git diff --check | 0 | No whitespace errors |

The privacy test runs with a synthetic flag and stubbed turn; it does not enable
production LangSmith tracing or export private content. Existing model-generated
approval/durable authorization integration evidence is retained from the earlier
52-test suite, not claimed newly run. No real OpenAI diagnostic, paid request or
Cal.com lifecycle was repeated. Owner .env contents were not inspected or modified.

#### Acceptance and Phase 4 readiness

BLOCKED: full Phase 3 acceptance requires the final-image packaged lifecycle and
all applicable quality checks. Quality passed; the mandatory container check was
not executable because the Engine prerequisite failed. This is an observed
environmental blocker; no application defect was demonstrated by this attempt.
Restore Engine responsiveness, then verify image/source, the expanded Mock-only
CLI scenario (including exactly three independent actions and replacement-UID
cancellation), and isolated cleanup. Phase 4 has not started and remains pending
Phase 3 acceptance and separate authorization. No commit or push was performed.

### Owner-restarted Engine: successful final acceptance

This final run resolves the earlier blockers without removing their historical
records. The owner restarted Docker Desktop; the updater did not restart/reset the
Engine or force-kill its processes. Existing legitimate Phase 3 changes were
preserved. No application code, dependency, migration or Compose definition changed,
so the historical 52-test infrastructure result is retained rather than rerun.
Current runtime checks below used real isolated PostgreSQL/Redis and Mock providers.

#### Docker Engine, image and isolation

Bounded docker version --format '{{.Server.Version}}' and docker compose version
both exited 0, returning Engine 29.7.2 and Compose v5.5.0. Bounded image/container
inspection also exited 0. The existing three acceptance containers were found
stopped and reused with python3 /private/tmp/calpilot-phase3-stack.py up, exit 0.
No additional project, image rebuild or owner configuration was needed.

The backend image identity was independently observed as:

```text
sha256:266bf08f5f7fdb5c2fa5c24a4356085cdba881c4c1aa3aca98ab60f7fd174f78
```

All 47 packaged application, migration, CLI and configuration file SHA-256 values
matched the current workspace manifest; all 65 installed runtime package versions
matched uv.lock. The image's conversation turn method contains the tracing guard.
Image configuration contains no built-in credential values. The running backend
was this exact image, UID 10001, without a root .env file. Runtime assertions checked
Mock Mode, blank external API keys and the dedicated synthetic database/Redis
configuration without printing values.

Backend, PostgreSQL and Redis were healthy. Container labels and mounts belonged
only to calpilot-phase3-acceptance; only backend 127.0.0.1:18001 was published.
The database and Redis had no published ports. Liveness and readiness each returned
HTTP 200. No owner database, Redis data or persistent volume was used.

#### Complete packaged Mock CLI lifecycle

Inspected the original temporary harness, then reused its Compose/CLI approach in
an extended local-only harness, /private/tmp/calpilot-phase3-final-verify.py. It
executed the actual packaged chat_cli.py in three separate CLI processes, resuming
the same synthetic session. The application workflow and authorization mechanism
were not replaced or bypassed by the harness.

1. Requested a 30-minute meeting on a future weekday afternoon with no attendee.
   The persisted clarification requested both missing attendee name and email.
2. Supplied a clearly synthetic attendee, retrieved three actual Mock-provider slots
   and selected displayed slot 2. The exact creation preview was displayed; a
   read-only audit verified its persisted start matched that slot.
3. Submitted quoted confirmation text. The action remained PENDING with no
   confirmation timestamp and zero operation attempts/dispatches.
4. Resumed the CLI and explicitly confirmed creation. The mock booking succeeded,
   and listing returned it through the shared BookingService.
5. Requested a contextual one-hour-later move, reviewed its exact preview and
   separately approved it. The structured rescheduling_succeeded event was emitted.
6. Durable records verified replacement_booking_uid differed from
   original_booking_uid and retained the previous-UID relationship. Contextual
   cancellation prepared against replacement_booking_uid, never the original.
   The CLI exited with cancellation still PENDING and only two dispatch attempts.
7. Resumed again and independently confirmed cancellation. The final provider
   booking status and authoritative conversation context were cancelled, referring
   to replacement_booking_uid with original_booking_uid preserved as history.

Exactly three distinct action identities, immutable payload identities, approval
message/request identities and confirmation timestamps were verified in this new
session. Each action was SUCCEEDED, had durable explicit_authorization evidence,
and had exactly one dispatched operation attempt. Approval inputs were Confirm,
Go ahead and Confirm in separate user turns. These were authorized synthetic
user-approval events supplied by the isolated Mock harness, not new owner-approved
live calendar mutations. Automated approvals were guarded by Mock-only runtime
assertions and blank external credentials. Observed prompts, previews and response
labels were English; no private transcript or business identifier is committed.

#### Privacy, quality and source preservation

The existing host privacy regression passed again. The final image also executed
its equivalent semantics with a stubbed synthetic turn and a temporary test-only
tracing flag: the conversation-wide context reported enabled=false. No production
LangSmith tracing, private export or model request was enabled. The lifecycle also
proved quoted consent did not authorize dispatch; existing model-generated approval
and PostgreSQL safety integration results remain historical evidence.

| Exact command / check | Exit | Newly observed result |
| --- | --- | --- |
| Bounded docker version --format '{{.Server.Version}}' | 0 | Engine 29.7.2 responsive |
| Bounded docker compose version | 0 | Compose v5.5.0 |
| Bounded docker image inspect calpilot-backend:local | 0 | Exact expected final image present |
| python3 /private/tmp/calpilot-phase3-stack.py up | 0 | Existing isolated project reused without rebuild; three services healthy |
| python3 /private/tmp/calpilot-phase3-final-verify.py | 0 | Image/source/lock proof, health, CLI help, full staged lifecycle, three approvals/dispatches, linked replacement and final cancelled |
| python3 /private/tmp/calpilot-phase3-final-audit.py | 0 | Persisted missing fields/slot 2 mapping, distinct payload identities and runtime privacy guard verified |
| UV_CACHE_DIR=/private/tmp/calpilot-uv-cache make check | 0 | 174 passed in 5.02s; strict mypy 47 files, Ruff, Markdown, repository checks and formatting 64 files passed |
| UV_CACHE_DIR=/private/tmp/calpilot-uv-cache uv run --locked pytest backend/tests/unit/agent/test_understanding.py::test_conversation_disables_environment_enabled_private_tracing -q | 0 | 1 passed in 0.78s |
| UV_CACHE_DIR=/private/tmp/calpilot-uv-cache uv lock --check --offline | 0 | 98 packages; no dependency changes |
| python3 /private/tmp/calpilot-phase3-stack.py down | 0 | Only isolated containers and network removed; persistent volumes retained |
| Bounded docker ps filtered to the acceptance project and docker volume inspect | 0 | No acceptance containers remain; both named volumes still exist |
| git check-ignore .env | 0 | .env ignored |
| git ls-files -- .env | 0 | Empty: .env untracked |
| git diff --cached --name-only -- .env | 0 | Empty: .env unstaged |
| git diff --check | 0 | Final whitespace review passed |

No live OpenAI diagnostic, paid request or real Cal.com mutation was repeated.
Source/lock/migration state was preserved; no rebuild was necessary. The local
acceptance helpers are outside the repository and do not add dependencies. Final
documentation and Git diff review retain the earlier failures and distinguish
new checks from historical results. Phase 3 is ACCEPTED; Phase 4 is ready for a
separate instruction and has not started. No commit or push was performed.
