"""Read-only verification of synthetic browser actions in the isolated test image."""

import asyncio
import json
import sys
from uuid import UUID

from sqlalchemy import select

from app.core.config import load_settings
from app.core.resources import Resources, managed_resources
from app.db.models import Action, OperationAttempt, Task
from app.domain.enums import ActionState, ActionType, Mode


async def main():
    settings = load_settings()
    assert settings.app_env.value == "test" and settings.app_mode == Mode.MOCK
    sid, token, scenario = UUID(sys.argv[1]), sys.argv[2], sys.argv[3]
    async with managed_resources(settings) as r:
        assert isinstance(r, Resources)
        context = json.loads(await r.redis.get("calpilot:web:browser:" + token))
        workspace = UUID(context["workspace"])
        assert await r.redis.sismember(
            f"calpilot:web:workspace:{workspace}:mock:sessions", str(sid)
        )
        async with r.database.sessions() as db:
            actions = list(await db.scalars(select(Action).where(Action.session_id == sid)))
            attempts = list(
                await db.scalars(
                    select(OperationAttempt).where(
                        OperationAttempt.action_id.in_([a.id for a in actions])
                    )
                )
            )
            mutations = [a for a in attempts if a.details.get("kind") == "mutation"]
            if scenario in {"dependent", "partial", "recommendations"}:
                task = await db.scalar(
                    select(Task).where(
                        Task.session_id == sid, Task.parameters.has_key("agent_state")
                    )
                )
                assert task is not None
                ctx = task.parameters["agent_state"]
                if scenario == "dependent":
                    assert len(actions) == len(mutations) == 3
                    assert all(
                        a.state == ActionState.SUCCEEDED
                        and a.confirmation_evidence["source"] == "button"
                        for a in actions
                    )
                    assert len({a.confirmation_evidence["event_id"] for a in actions}) == 3
                    assert [t["status"] for t in ctx["plan"]["ordered_tasks"]] == [
                        "succeeded",
                        "succeeded",
                    ]
                    cancellation = next(a for a in actions if a.kind == ActionType.CANCEL)
                    created = [a for a in actions if a.kind == ActionType.BOOK]
                    original = next(
                        a
                        for a in created
                        if a.external_booking_uid == cancellation.payload["request"]["uid"]
                    )
                    replacement = next(a for a in created if a.id != original.id)
                    assert (
                        replacement.payload["request"]["start"]
                        == original.payload["request"]["start"]
                    )
                elif scenario == "partial":
                    assert len(actions) == 2 and len(mutations) == 1
                    assert [t["status"] for t in ctx["plan"]["ordered_tasks"]] == [
                        "succeeded",
                        "rejected",
                        "blocked",
                    ]
                else:
                    assert len(actions) == 2 and len(mutations) == 1
                    assert sum(a.state == ActionState.PENDING for a in actions) == 1
                print("PASS: advanced browser scenario durable action counts and task outcomes")
                return
            if scenario == "pending":
                assert len(actions) == 1 and actions[0].state == ActionState.PENDING
                assert not mutations
                print("PASS: current preview has no mutation dispatch")
                return
            if scenario == "unknown":
                assert len(actions) == len(mutations) == 1
                assert actions[0].state == ActionState.UNKNOWN
                assert any(a.details.get("kind") == "reconciliation" for a in attempts)
                print("PASS: UNKNOWN reconciliation dispatched no second mutation")
                return
            assert len(actions) == len(mutations) == 3
            assert len({a.action_id for a in mutations}) == 3
            assert all(a.details.get("dispatched") for a in mutations)
            assert all(
                a.state == ActionState.SUCCEEDED and a.confirmation_evidence["source"] == "button"
                for a in actions
            )
            assert len({a.confirmation_evidence["event_id"] for a in actions}) == 3
            by_kind = {a.kind: a for a in actions}
            original = by_kind[ActionType.BOOK].external_booking_uid
            replacement = by_kind[ActionType.RESCHEDULE].external_booking_uid
            assert replacement != original
            assert by_kind[ActionType.RESCHEDULE].result["previous_uid"] == original
            assert by_kind[ActionType.CANCEL].payload["request"]["uid"] == replacement
        final = (
            await r.scheduling.for_workspace(workspace).for_session(sid).bookings.get(replacement)
        )
        assert final.status.value == "cancelled" and final.previous_uid == original
        print(
            "PASS: three independent browser approvals, one dispatch each; "
            "replacement verified cancelled"
        )


asyncio.run(main())
