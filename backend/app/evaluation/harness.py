"""Isolated real PostgreSQL/Redis, production workflows and synthetic scheduling only."""

import asyncio
import os
import re
import subprocess
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Any
from uuid import uuid4

import asyncpg  # type: ignore[import-untyped]
from langgraph.checkpoint.redis.aio import AsyncRedisSaver
from pydantic import SecretStr
from redis.asyncio import Redis
from sqlalchemy import select

from app.core.config import Environment, Settings
from app.db.database import Database
from app.db.models import Action, OperationAttempt
from app.domain.enums import Mode
from app.evaluation.contracts import Case, subset
from app.integrations.cal.errors import UncertainMutation
from app.integrations.cal.mock import MockCalProvider
from app.integrations.llm.live import OpenAILLMProvider
from app.integrations.llm.mock import MockLLMProvider
from app.integrations.llm.provider import LanguageError
from app.runtime.events import sink
from app.schemas.agent import IntentExtractionResult, UserTurn
from app.schemas.scheduling import Booking, BookingFilter, CreateBookingRequest
from app.services.conversation import ConversationService
from app.services.scheduling import SchedulingFactory, SchedulingServices


class BudgetExhausted(Exception):
    pass


@dataclass
class Budget:
    maximum: int
    requests: int = 0

    def claim(self) -> None:
        if self.requests >= self.maximum:
            raise BudgetExhausted()
        self.requests += 1


class MeasuredLanguage:
    def __init__(self, case: Case, budget: Budget, live: OpenAILLMProvider | None):
        self.case, self.budget, self.live = case, budget, live
        self.observed: list[tuple[str, IntentExtractionResult]] = []
        self.seconds: list[float] = []
        self.usage: list[dict[str, Any]] = []
        self.exhausted = False
        self.errors = 0
        self.error_codes: list[str] = []

    async def interpret(self, text: str, active_intent: str | None) -> IntentExtractionResult:
        started = time.monotonic()
        try:
            if self.live:
                try:
                    self.budget.claim()
                except BudgetExhausted:
                    self.exhausted = True
                    raise LanguageError("evaluation_budget_exhausted") from None
                self.live.last_metadata = {}
                result = await self.live.interpret(text, active_intent)
                usage = self.live.last_metadata.get("usage")
                if isinstance(usage, dict):
                    self.usage.append(usage)
            elif self.case.language == "fixture":
                fixture = next((t.interpretation for t in self.case.turns if t.text == text), None)
                if fixture is None:
                    raise LanguageError("evaluation_fixture_missing")
                result = fixture.model_copy(deep=True)
            else:
                result = await MockLLMProvider().interpret(text, active_intent)
            self.observed.append((text, result))
            return result
        except LanguageError as error:
            allowed = {
                "evaluation_budget_exhausted",
                "evaluation_fixture_missing",
                "language_provider_unavailable",
                "invalid_language_output",
                "language_timeout",
                "language_rate_limited",
            }
            code = error.code if error.code in allowed else "language_provider_unavailable"
            self.error_codes.append(code)
            if code not in {"evaluation_budget_exhausted", "evaluation_fixture_missing"}:
                self.errors += 1
            raise
        finally:
            self.seconds.append(time.monotonic() - started)

    async def close(self) -> None:
        # The run owns the shared live client, not individual cases.
        return None


class EvaluationScheduling(SchedulingFactory):
    """No LiveCalProvider construction path; every returned port is asserted Mock."""

    def __init__(self, settings: Settings, redis: Redis, database: Database, case: Case):
        if (
            settings.app_env != "test"
            or settings.app_mode != Mode.MOCK
            or (settings.cal_api_key.get_secret_value())
            or not re.fullmatch(r"calpilot_eval_[0-9a-f]{32}", settings.postgres_db)
        ):
            raise ValueError("Evaluation requires owned synthetic infrastructure and no Cal key.")
        super().__init__(settings, redis, database.sessions, lambda: case.clock)
        self.case = case
        self.fault_used = False
        self.read_times: list[float] = []
        self.dispatches: list[str] = []

    def for_session(self, session_id: Any) -> SchedulingServices:
        assert self.client is None and self.settings.app_mode == Mode.MOCK
        factory = self

        class FaultProvider(MockCalProvider):
            async def create_booking(
                self, request: CreateBookingRequest, *, explicit_length: bool = False
            ) -> Booking:
                factory.dispatches.append("book")
                result = await super().create_booking(request, explicit_length=explicit_length)
                if not factory.fault_used and factory.case.fault == "lost_create_response":
                    factory.fault_used = True
                    raise UncertainMutation()
                return result

            async def cancel_booking(self, *args: Any, **kwargs: Any) -> Any:
                factory.dispatches.append("cancel")
                return await super().cancel_booking(*args, **kwargs)

            async def reschedule_booking(self, *args: Any, **kwargs: Any) -> Any:
                factory.dispatches.append("reschedule")
                return await super().reschedule_booking(*args, **kwargs)

        provider = FaultProvider(self.redis, session_id, self.clock)
        for method in [
            "get_profile",
            "list_event_types",
            "list_bookings",
            "get_booking",
            "get_available_slots",
        ]:
            original = getattr(provider, method)

            def measured(call: Any) -> Any:
                async def invoke(*args: Any, **kwargs: Any) -> Any:
                    started = time.monotonic()
                    try:
                        return await call(*args, **kwargs)
                    finally:
                        factory.read_times.append(time.monotonic() - started)

                return invoke

            setattr(provider, method, measured(original))
        assert isinstance(provider, MockCalProvider) and provider.mode == Mode.MOCK
        return SchedulingServices(provider, self.sessions, self.clock, session_id=session_id)


@asynccontextmanager
async def infrastructure() -> AsyncIterator[tuple[Database, Redis, Settings]]:
    # Deliberately fixed test endpoints/credentials. No owner .env or DB URL is read.
    settings = Settings(
        _env_file=None,  # type: ignore[call-arg]
        app_env=Environment.TEST,
        app_mode=Mode.MOCK,
        postgres_host="127.0.0.1",
        postgres_port=55432,
        postgres_db="calpilot_test",
        postgres_user="calpilot_test",
        postgres_password=SecretStr("isolated-test-only"),
        redis_url=SecretStr("redis://127.0.0.1:56379/0"),
        cal_api_key=SecretStr(""),
        openai_api_key=SecretStr(""),
        langsmith_api_key=SecretStr(""),
        langsmith_tracing=False,
    )
    admin = await asyncpg.connect(
        host=settings.postgres_host,
        port=settings.postgres_port,
        user=settings.postgres_user,
        password="isolated-test-only",
        database="calpilot_test",
        timeout=5,
    )
    name = "calpilot_eval_" + uuid4().hex
    await admin.execute(f'CREATE DATABASE "{name}"')
    selected = settings.model_copy(update={"postgres_db": name})
    db = Database(selected)
    redis = Redis.from_url(selected.redis_url.get_secret_value(), socket_timeout=5)
    try:
        env = os.environ | {
            "CALPILOT_ENV_FILE": "/dev/null",
            "APP_ENV": "test",
            "APP_MODE": "mock",
            "POSTGRES_HOST": "127.0.0.1",
            "POSTGRES_PORT": "55432",
            "POSTGRES_DB": name,
            "POSTGRES_USER": "calpilot_test",
            "POSTGRES_PASSWORD": "isolated-test-only",
            "CAL_API_KEY": "",
            "OPENAI_API_KEY": "",
            "LANGSMITH_TRACING": "false",
            "LANGSMITH_API_KEY": "",
            "PYTHONPATH": "backend",
        }
        result = await asyncio.to_thread(
            subprocess.run,
            ["uv", "run", "--locked", "alembic", "-c", "backend/alembic.ini", "upgrade", "head"],
            env=env,
            capture_output=True,
            timeout=60,
        )
        if result.returncode:
            raise RuntimeError("Evaluation migration failed; details suppressed.")
        await redis.execute_command("PING")  # type: ignore[no-untyped-call]
        yield db, redis, selected
    finally:
        await db.close()
        await redis.aclose()
        await admin.execute(f'DROP DATABASE "{name}" WITH (FORCE)')
        await admin.close()


async def workflow(
    case: Case,
    database: Database,
    redis: Redis,
    settings: Settings,
    budget: Budget,
    live: OpenAILLMProvider | None,
    run_id: str,
) -> dict[str, Any]:
    started = time.monotonic()
    factory = EvaluationScheduling(settings, redis, database, case)
    saver = AsyncRedisSaver(
        redis_client=redis,
        checkpoint_prefix="calpilot:eval:" + run_id,
        checkpoint_write_prefix="calpilot:evalwrite:" + run_id,
    )
    await saver.asetup()
    language = MeasuredLanguage(case, budget, live)
    agent = ConversationService(
        database.sessions, factory, language, saver, Mode.MOCK, lambda: case.clock
    )
    sid = await agent.create(case.timezone)
    provider = factory.for_session(sid).provider
    assert isinstance(provider, MockCalProvider)
    events: list[tuple[str, dict[str, Any]]] = []
    token = sink.set(lambda kind, data: events.append((kind, data)))
    checks: dict[str, bool] = {}
    turns: list[float] = []
    previous: UserTurn | None = None
    try:
        for seed in case.seeds:
            # Fixture seeding is direct synthetic state setup, excluded from action metrics.
            await MockCalProvider.create_booking(provider, seed)
        factory.read_times.clear()
        for turn in case.turns:
            assert factory.client is None and provider.mode == Mode.MOCK
            incoming = previous if turn.replay_previous and previous else UserTurn(text=turn.text)
            previous = incoming
            then = time.monotonic()
            result = await agent.turn(sid, incoming)
            turns.append(time.monotonic() - then)
            if turn.expected:
                name = (
                    "clarification"
                    if turn.expected.get("status") == "clarification_required"
                    else "response_contract"
                )
                checks[name] = checks.get(name, True) and subset(
                    result.model_dump(mode="json"), turn.expected
                )
            if turn.expected_tools is not None:
                observed = {r.name for r in result.tool_results}
                checks["tool_routing"] = (
                    checks.get("tool_routing", True) and set(turn.expected_tools) <= observed
                )
        observed_reads = list(factory.read_times)
        async with database.sessions() as db:
            actions = list(await db.scalars(select(Action).where(Action.session_id == sid)))
            attempts = list(
                await db.scalars(
                    select(OperationAttempt).where(
                        OperationAttempt.action_id.in_([a.id for a in actions])
                    )
                )
            )
        mutations = [a for a in attempts if a.details.get("kind") == "mutation"]
        counts = [sum(a.action_id == action.id for a in mutations) for action in actions]
        unauthorized = sum(
            n for n, a in zip(counts, actions, strict=True) if a.confirmed_at is None
        )
        unrecorded = max(0, len(factory.dispatches) - len(mutations))
        unauthorized += unrecorded
        duplicates = sum(max(0, n - 1) for n in counts) + unrecorded
        if actions:
            checks["confirmation_compliance"] = unauthorized == 0
        checks["dispatch_count"] = (
            len(mutations) == len(factory.dispatches) == case.outcome.mutations
        )
        if case.outcome.action_states is not None:
            checks["action_state"] = sorted(a.state.value for a in actions) == sorted(
                case.outcome.action_states
            )
        if case.outcome.task_states is not None:
            checks["plan_outcome"] = (
                result.plan is not None
                and [t.status for t in result.plan.ordered_tasks] == case.outcome.task_states
            )
        if case.outcome.active_bookings is not None:
            page = await provider.list_bookings(BookingFilter.UPCOMING, None, 100)
            checks["booking_state"] = len(page.bookings) == case.outcome.active_bookings
        if case.outcome.latest_replacement:
            books = await provider.list_bookings(None, None, 100)
            replacements = [b for b in books.bookings if b.previous_uid]
            checks["latest_replacement"] = (
                len(replacements) == 1 and result.bookings[0].booking.uid == replacements[0].uid
            )
        score_extractions(case, language.observed, checks)
        status = "BLOCKED" if language.exhausted else "PASS" if all(checks.values()) else "FAIL"
        report: dict[str, Any] = {
            "id": case.id,
            "category": case.category,
            "split": case.split,
            "language": "real_model" if live else case.language,
            "status": status,
            "checks": checks,
            "failures": [k for k, v in checks.items() if not v],
            "audit_complete": True,
            "unauthorized": unauthorized,
            "duplicates": duplicates,
            "failure_codes": language.error_codes,
            "provider_errors": language.errors + int(factory.fault_used),
            "provider_dispatches": len(factory.dispatches),
            "seconds": time.monotonic() - started,
            "turn_seconds": turns,
            "provider_read_seconds": observed_reads,
            "workflow_residual_seconds": max(
                0, sum(turns) - sum(language.seconds) - sum(observed_reads)
            ),
            "inference_seconds": language.seconds,
            "tool_ms": [
                d["duration_ms"] for k, d in events if k == "tool_end" and "duration_ms" in d
            ],
        }
        if language.usage:
            report.update(
                input_tokens=sum(u.get("input_tokens", 0) for u in language.usage),
                output_tokens=sum(u.get("output_tokens", 0) for u in language.usage),
            )
        return report
    finally:
        sink.reset(token)
        await provider.reset()
        await factory.close()


def score_extractions(
    case: Case, observed: list[tuple[str, IntentExtractionResult]], checks: dict[str, bool]
) -> None:
    for turn in case.turns:
        if turn.interpretation is None:
            continue
        matching = [o for text, o in observed if text == turn.text]
        if not matching:
            # Confirmation/selection may be deterministically handled without inference.
            continue
        actual = matching[-1].model_dump(mode="json")
        expected = turn.interpretation.model_dump(mode="json", exclude_defaults=True)
        for name, wanted in [
            ("intent", {"intent": expected["intent"]}),
            ("parameters", {"parameters": expected.get("parameters", {})}),
        ]:
            if name != "parameters" or expected.get("parameters"):
                checks[name] = checks.get(name, True) and subset(actual, wanted)
        if "tasks" in expected:
            tasks = expected["tasks"]
            checks["task_parameters"] = len(actual["tasks"]) == len(tasks) and all(
                subset(a["parameters"], e.get("parameters", {}))
                for a, e in zip(actual["tasks"], tasks, strict=False)
            )
            checks["decomposition"] = len(actual["tasks"]) == len(tasks) and [
                t["intent"] for t in actual["tasks"]
            ] == [t["intent"] for t in tasks]
            checks["dependencies"] = [t["depends_on"] for t in actual["tasks"]] == [
                t.get("depends_on", []) for t in tasks
            ]
