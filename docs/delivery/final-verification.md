# Final Product Verification

Phase 8 delivery preparation, initially verified 2026-11-27. Later owner-authorized
acceptance fixes are recorded in the [feedback report](../development/phase8-feedback-report.md);
that report supersedes initial runtime evidence for changed source.
Local verification does not authorize paid inference, real scheduling, tracing uploads,
publication or submission. The [Phase 8 report](../development/phase8-report.md) records
release identity and actual results. The [submission checklist](submission-checklist.md)
tracks remaining owner actions.

## Capability matrix

PASS means observed evidence in the stated column, not universal reliability.
Actual OpenAI means the production language provider with isolated synthetic scheduling.
Historical Cal.com means earlier read diagnostics or the owner-run terminal lifecycle,
not current browser verification. Every current Live browser row remains
PENDING_OWNER_ACTION. Unsupported scope is explicitly listed below the table.

| Capability | Implemented | Automated Mock verification | Actual OpenAI / synthetic scheduling | Historical real Cal.com | Current Live browser |
| --- | --- | --- | --- | --- | --- |
| Create booking | Yes | PASS | PASS | PASS, owner-approved terminal lifecycle | PENDING_OWNER_ACTION |
| List bookings | Yes | PASS | PASS | PASS, reads and lifecycle | PENDING_OWNER_ACTION |
| Reschedule | Yes | PASS, replacement UID | PASS, ordinal/context | PASS, replacement and previous UID relationship | PENDING_OWNER_ACTION |
| Cancel | Yes | PASS | PASS, latest replacement | PASS, final cancelled state | PENDING_OWNER_ACTION |
| Multi-turn clarification/context | Yes | PASS | PASS, retained primary attendee/time | NOT_TESTED as Agent conversation | PENDING_OWNER_ACTION |
| Independent human approval | Yes | PASS, durable records and stale/replay rejection | PASS, separate scripted approvals | PASS, three separate owner approvals | PENDING_OWNER_ACTION |
| SSE execution events | Yes | PASS, actual incremental browser frames | Shared service tested; browser transport NOT_TESTED with OpenAI | NOT_TESTED | PENDING_OWNER_ACTION |
| Conversation persistence/reload | Yes | PASS | Checkpoint-backed turns PASS; restart NOT_TESTED with OpenAI | NOT_TESTED | PENDING_OWNER_ACTION |
| Bounded sequential planning | Yes | PASS | PASS, dependent cancel/book | NOT_TESTED | PENDING_OWNER_ACTION |
| Daily summary | Yes | PASS, arithmetic and partial results | PASS | NOT_TESTED as Agent summary | PENDING_OWNER_ACTION |
| Available-slot ranking | Yes | PASS, hard filters and selection | PASS, hard/flexible windows | Slots read PASS; ranking NOT_TESTED live | PENDING_OWNER_ACTION |
| Additional guests | Yes, ordinary supported types | PASS, validation/preservation and HTTP-mocked adapter | PASS, explicit guest and quoted approval | NOT_TESTED; documented support is not live verification | PENDING_OWNER_ACTION |
| UNKNOWN/recovery/reconciliation | Yes, conservative/on-demand | PASS, no blind retry and fenced recovery | NOT_TESTED with injected uncertainty under OpenAI | NOT_TESTED as full recovery lifecycle | PENDING_OWNER_ACTION |
| Developer Mode | Yes, allowlisted actual events | PASS | Backend usage observed; Live browser panel NOT_TESTED | NOT_TESTED | PENDING_OWNER_ACTION |
| LangSmith metadata delivery | Yes, opt-in only | PASS, mocked SDK and privacy guards | NOT_TESTED actual delivery | Not applicable | NOT_TESTED, optional |

Unsupported: public authentication/cloud hosting, arbitrary calendar-event mirroring,
contact memory, persisted personal preferences, a full calendar visualization, parallel
Agents, unbounded planning, automatic compensation and uncertain-mutation retry.
Guest calendars are not independently availability-checked. Plans allow bounded
sequential tasks with finite earlier dependencies. SSE is execution/event streaming,
not LLM token streaming; durable history replaces event replay on reconnect.

## Reviewer reproduction

The normal fresh-clone quickstart is in [README](../../README.md). It needs Git, Make
and Docker/Compose; host Python/Node are only needed for contributor tooling.
Do not overwrite an existing .env or change a password belonging to an existing volume.

For a credential-free isolated review when port 3000 is occupied, use these commands
from the repository root. Compose 2.24.4+ is required for the override syntax:

```sh
export POSTGRES_PASSWORD=isolated-stack-only
export CALPILOT_REVIEW_PORT=13000
docker compose --env-file /dev/null -p calpilot-phase5-acceptance -f compose.yml -f compose.review.yml config --quiet
docker compose --env-file /dev/null -p calpilot-phase5-acceptance -f compose.yml -f compose.review.yml up --build -d --wait --wait-timeout 120
# Open http://localhost:13000
```

The legacy project name matches existing browser-test record audits. The reviewer
file forces Mock Mode, empty external keys, disabled tracing, matching allowed
origins and separate review_postgres_data/review_redis_data volumes. Existing ordinary
and earlier acceptance volumes are preserved. Changing CALPILOT_REVIEW_PORT changes
both loopback publishing and allowed origins. Use an available port; do not stop
unrelated services. This is synthetic local test configuration, not a Live deployment.

For browser tests, install Node 22.22.2, then:

```sh
make frontend-install
cd frontend
npx playwright install chromium
cd ..
PLAYWRIGHT_BASE_URL=http://localhost:13000 make test-e2e
```

Use the matching address if the review port changes. Browser tests include synthetic
Mock approvals and guarded record audits; never run them against Live Mode.

Stop safely, retaining volumes:

```sh
docker compose --env-file /dev/null -p calpilot-phase5-acceptance -f compose.yml -f compose.review.yml down
```

The reviewer override was built and started from a clean source-only export, without
owner .env, local node_modules, virtual environments or temporary runtime dependencies.
All four services became healthy; only frontend loopback 13000 was published. Default
port 3000 topology was configuration-validated; runtime used 13000 because the owner's
ordinary application occupied 3000. Packaged source/runtime, migrations, asset hashes,
privacy, browser and volume-retention observations are in the Phase 8 report.
A later rerun reuses its review volumes; do not delete them as a routine reset.

## Owner-operated Live browser acceptance

Status: **PENDING_OWNER_ACTION**. No Phase 8 paid request or live Cal.com mutation
is authorized or executed by this document. Obtain fresh owner authorization for
paid inference and the designated real test. Do not reuse the unused Phase 7.1 budget.
Agree a bounded test session; browser runtime has finite per-turn timeouts/retries,
not the evaluation runner's cumulative paid-attempt ledger.

Use the normal deployment, not compose.review.yml. Privately configure the existing
ignored .env with matching POSTGRES_PASSWORD, Cal.com/OpenAI keys, OPENAI_MODEL,
DEFAULT_TIMEZONE and APP_MODE=live. Keep LANGSMITH_TRACING=false and
CALPILOT_SANITIZED_TRACING=false. Do not put credentials into terminal command history
or show .env on a recording. Supported event types are ordinary non-recurring individual
meetings with the intended duration; seats/payments and unsupported custom-field variants
are excluded. If multiple suitable event types exist, explicitly select the intended
provider-returned candidate. Use an owner-controlled test attendee and future slots.

Finish or safely resolve admitted work before switching modes. Build and explicitly
recreate the normal backend/frontend so configuration and Nginx upstream addresses are
current. These commands preserve database/Redis volumes:

```sh
APP_MODE=live docker compose build backend frontend
APP_MODE=live docker compose up -d --wait postgres redis
APP_MODE=live docker compose up -d --no-deps --force-recreate --wait --wait-timeout 120 backend
APP_MODE=live docker compose up -d --no-deps --force-recreate --wait --wait-timeout 120 frontend
# Open http://localhost:3000; reload, check LIVE MODE, and start a new conversation.
```

Compose forwards APP_MODE, API keys, configured model and timezone into backend.
A shell assignment alone or docker compose start does not recreate existing containers.
Inspect the browser Settings for the expected model/timezone and confirm **Provider
connected**, which follows an account read. Key-configured indicators alone do not
prove model access. The first authorized language query provides actual model evidence.

Perform the following manually; replace braces privately and never commit identities:

1. Query `List my meetings on {TEST_DATE}` and check actual provider records/completeness.
2. Request `Book a 30 minute meeting on {TEST_DATE} afternoon with {TEST_NAME}` using
   the intended supported event type. Supply the attendee email only when asked.
3. Resolve event-type ambiguity and select one actual available slot. Inspect the
   complete immutable preview: attendee, guests, duration, date/time and timezone.
4. Independently approve **Confirm booking** only if correct. Verify accepted provider
   state; query the created booking and compare its actual time and attendee.
5. Request `Move it one hour later`. If unavailable, explicitly select another actual
   slot. Compare original and proposed times in the new preview.
6. Independently approve **Confirm reschedule** only if correct. Verify the replacement
   booking's actual time/status and previous-UID relationship where returned. Keep
   identifiers private; subsequent context must use the latest verified UID.
7. Request `Actually, cancel it`. Review the intended current booking; independently
   approve **Confirm cancellation**. Verify the final cancelled state with provider
   evidence, not only optimistic assistant text. Cancelled records may leave the
   active agenda; that absence alone is not cancellation proof.

If UNKNOWN occurs, stop the lifecycle and all further writes. Reload durable state
and use the read-only status/reconciliation control. Preserve UNKNOWN if evidence is
inconclusive; never repeat the write or infer non-dispatch from elapsed time. Do not
perform hidden cleanup or create an extra meeting for presentation. Every new mutation
needs another exact preview and independent owner approval.

Retain private evidence locally. Report only the tested release SHA, configured model,
scenario steps, separate approval count, final status, and sanitized original_booking_uid /
replacement_booking_uid relationships. Never commit actual participant/account/event/
booking/action identifiers, payload hashes, credentials or raw terminal/browser exports.
Until supplied, all current Live browser lifecycle assertions remain pending.

## Optional LangSmith check

Status: **NOT_TESTED**, optional for the original challenge. Only after separate
explicit owner authorization, configure LANGSMITH_API_KEY privately and run:

```sh
make install
LANGSMITH_TRACING=false make verify-tracing ARGS=--send
```

This existing command sends one synthetic metadata-only diagnostic span and makes no
model or scheduling call. It does not require enabling automatic tracing or product
export. Expected console evidence is status PASS with a newly generated trace reference;
a FAIL/BLOCKED is not proof of delivery. In LangSmith, inspect project
**calpilot-sanitized** and find that reference with conversation.turn, empty inputs and
outputs, and finite allowlisted status/mode/duration metadata. Verify that prompts,
participants, titles, booking/session/action identifiers, credentials and private state
are absent. Legacy LANGSMITH_PROJECT does not select this fixed sanitized project.

Product export additionally requires CALPILOT_SANITIZED_TRACING=true and a recreated
backend, under separate authorization. Keep LANGSMITH_TRACING=false; the conversation-
wide guard remains in force. Partial/best-effort export never changes scheduling results.
Record actual dashboard evidence only after inspection; no trace is sent in Phase 8.

## Screenshots and demo

The initial four actual synthetic screenshots were captured from the isolated reviewer app and
visually inspected at 1600 × 1050. No screenshot was fabricated or populated with live
data. The banner and footer identify Mock Mode; the right agenda shows today while the
conversation's example booking is on a future weekday.

- [Current workspace with selected-date agenda](images/workspace-current.png).
- [Current single approval preview](images/confirmation-current.png).
- [Initial workspace and available slots](images/workspace.png).
- [Independent booking confirmation](images/confirmation.png).
- [Daily summary of the synthetic meeting](images/daily-summary.png).
- [Developer Mode with actual read events](images/developer.png).

The [demo script](demo-script.md) is ready. An actual screen recording remains
**PENDING_OWNER_ACTION**. Screenshots and the script do not satisfy that video requirement.

## Quality, CI and release status

Initial Phase 8 preparation reused unchanged-source infrastructure evidence. The
subsequent owner-feedback fixes rerun all applicable checks: 215 offline backend,
104 real-service integration and 30 frontend tests, plus fifty offline evaluation
cases. Final-image browser/source checks are recorded in the feedback report. The
regression total is 358 when all nine browser scenarios pass; evaluation cases are
reported separately. Earlier 343-test evidence remains historical.

The inspected base is 5aec8d8c0f1287ecbc5baef79b76182668524e6f on main. Public GitHub API
lookup found no Actions runs for that SHA. This is not a CI success or failure claim.
The proposed Phase 8 files are not committed/pushed; release-commit CI is
PENDING_OWNER_ACTION. Workflow inspection confirms five credential-independent jobs:
quality, integration/offline evaluation, build, frontend and browser. No paid model,
Cal.com mutation or trace upload is a CI requirement.

Delivery is **PENDING_OWNER_ACTION**, not unconditionally accepted. Remaining mandatory
artifacts/checks are the current Live browser lifecycle, the actual demo recording,
and a reviewed pushed release commit with accessible repository and observed CI jobs.
Optional LangSmith and actual live guests do not block the original challenge alone.
