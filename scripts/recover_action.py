"""Scoped on-demand action inspection/reconciliation. External reads only; no approval."""

import argparse
import asyncio
import json
from uuid import UUID

from app.core.config import load_settings
from app.core.resources import Resources, managed_resources
from app.domain.enums import Mode
from app.services.recovery.actions import ActionRecoveryService


async def run(args: argparse.Namespace) -> int:
    settings = load_settings()
    if settings.app_mode.value != args.mode:
        raise ValueError("Mode must match server configuration.")
    async with managed_resources(settings) as resources:
        if not isinstance(resources, Resources):
            raise ValueError("Resources unavailable.")
        service = ActionRecoveryService(
            resources.database.sessions,
            resources.scheduling.for_session(args.session),
            args.session,
            stale_seconds=settings.recovery_stale_seconds,
        )
        result = (
            await service.reconcile(args.action)
            if args.reconcile
            else await service.inspect(args.action)
        )
        print(
            json.dumps(
                {
                    "state": result.state.value,
                    "outcome": result.outcome.value,
                    "reason": result.reason,
                    "causal_proof": result.causal_proof,
                    "candidate_count": len(result.candidate_uids),
                    "new_confirmation_required": result.new_confirmation_required,
                }
            )
        )
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--session", type=UUID, required=True)
    parser.add_argument("--action", type=UUID, required=True)
    parser.add_argument("--mode", choices=[m.value for m in Mode], required=True)
    parser.add_argument("--reconcile", action="store_true")
    args = parser.parse_args()
    try:
        return asyncio.run(run(args))
    except Exception:
        print(
            json.dumps(
                {
                    "status": "recovery_required",
                    "reason": "Scoped recovery unavailable; private details suppressed.",
                }
            )
        )
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
