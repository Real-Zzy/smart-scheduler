"""Bounded evaluation entry point with sanitized JSON/Markdown artifacts."""

import argparse
import asyncio
import hashlib
import json
import os
import subprocess
import time
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

from dotenv import dotenv_values

from app.evaluation.contracts import Case, parse, validate_cli
from app.evaluation.harness import (
    Budget,
    MeasuredLanguage,
    infrastructure,
    score_extractions,
    workflow,
)
from app.evaluation.metrics import summarize
from app.integrations.llm.live import OpenAILLMProvider


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--dataset", type=Path, default=Path("evals/datasets/scheduling-v1.jsonl"))
    p.add_argument("--mode", choices=["offline", "extraction", "workflow"], default="offline")
    p.add_argument("--validate", action="store_true")
    p.add_argument("--category")
    p.add_argument("--case-id")
    p.add_argument("--max-cases", type=int, default=50)
    p.add_argument("--max-requests", type=int, default=0)
    p.add_argument("--repeat", type=int, default=1)
    p.add_argument("--concurrency", type=int, choices=[1], default=1)
    p.add_argument("--allow-paid", action="store_true")
    p.add_argument("--output", type=Path, default=Path("evals/artifacts"))
    return p


def validate_options(args: argparse.Namespace) -> None:
    if not 1 <= args.max_cases <= 100 or not 1 <= args.repeat <= 5:
        raise ValueError("Case/repeat limits must be bounded to 100 and five.")
    if args.mode != "offline" and (not args.allow_paid or not 1 <= args.max_requests <= 200):
        raise ValueError("Paid modes require --allow-paid and --max-requests between 1 and 200.")
    if args.mode == "offline" and args.allow_paid:
        raise ValueError("Offline mode does not accept paid inference.")


def source() -> dict[str, Any]:
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    status = subprocess.check_output(["git", "status", "--porcelain"], text=True)
    h = hashlib.sha256()
    paths = (
        subprocess.check_output(
            ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"]
        )
        .decode()
        .split("\0")
    )
    for name in sorted(set(paths) - {""}):
        p = Path(name)
        if p.is_file() and not name.startswith("evals/reports/"):
            h.update(name.encode())
            h.update(p.read_bytes())
    return {
        "git_revision": revision,
        "working_tree_modified": bool(status),
        "source_sha256": h.hexdigest(),
    }


def model() -> OpenAILLMProvider:
    # Read only the two required secret configuration fields; never print values.
    values = dotenv_values(os.getenv("CALPILOT_ENV_FILE", ".env"))
    key = os.getenv("OPENAI_API_KEY") or values.get("OPENAI_API_KEY") or ""
    configured = os.getenv("OPENAI_MODEL") or values.get("OPENAI_MODEL") or ""
    provider = OpenAILLMProvider(key, configured)
    # Evaluation budget counts HTTP attempts; no SDK retries are permitted here.
    provider.chat.max_retries = 0
    if provider.chat.root_async_client:
        provider.chat.root_async_client.max_retries = 0
    return provider


async def extraction(case: Case, budget: Budget, live: OpenAILLMProvider) -> dict[str, Any]:
    language = MeasuredLanguage(case, budget, live)
    started = time.monotonic()
    checks: dict[str, bool] = {}
    try:
        # One initial natural-language input per scenario; multi-turn completion is
        # evaluated separately by workflow mode, never inferred from this score.
        await language.interpret(case.turns[0].text, None)
        score_extractions(case, language.observed, checks)
        status = "PASS" if checks and all(checks.values()) else "FAIL"
    except Exception:
        status = "BLOCKED" if language.exhausted else "FAIL"
        if not language.exhausted:
            checks["structured_output"] = False
    report: dict[str, Any] = {
        "id": case.id,
        "category": case.category,
        "split": case.split,
        "observed_intents": [o.intent.value for _, o in language.observed],
        "observed_task_intents": [[t.intent.value for t in o.tasks] for _, o in language.observed],
        "observed_dependencies": [[t.depends_on for t in o.tasks] for _, o in language.observed],
        "observed_freed_time": [[t.use_freed_time for t in o.tasks] for _, o in language.observed],
        "language": "real_model",
        "status": status,
        "checks": checks,
        "failures": [k for k, v in checks.items() if not v],
        "failure_codes": language.error_codes,
        "provider_errors": language.errors,
        "seconds": time.monotonic() - started,
        "inference_seconds": language.seconds,
    }
    if language.usage:
        report.update(
            input_tokens=sum(u.get("input_tokens", 0) for u in language.usage),
            output_tokens=sum(u.get("output_tokens", 0) for u in language.usage),
        )
    return report


def markdown(report: dict[str, Any]) -> str:
    lines = [
        "# Agent Evaluation Results",
        "",
        f"Mode: {report['mode']}. Dataset: {report['dataset_version']}.",
        f"Model: {report['model'] or 'NOT_APPLICABLE'}. Run: {report['run_id']}.",
        f"Dataset SHA256: {report['dataset_sha256']}.",
        f"Requests: {report['actual_requests']} / {report['request_limit']}. "
        f"Complete selection: {report['complete']}.",
        "",
        "| Metric | Passed | Applicable | Rate |",
        "| --- | --- | --- | --- |",
    ]
    for name, value in report["summary"]["metrics"].items():
        rate = f"{value['rate']:.2%}" if value["rate"] is not None else "N/A"
        lines.append(f"| {name} | {value['passed']} | {value['applicable']} | {rate} |")
    lines += ["", "## Coverage and outcomes", "", "| Category | Cases |", "| --- | --- |"]
    for name, n in report["coverage"].items():
        lines.append(f"| {name} | {n} |")
    lines += ["", "## Dataset subsets", ""]
    for split, summary in report.get("splits", {}).items():
        lines.append(f"- {split}: {summary['outcomes']}.")
    lines += ["", "## Failures and unavailable cases", ""]
    for r in report["results"]:
        if r["status"] != "PASS":
            lines.append(
                f"- {r['id']}: {r['status']} — "
                f"{', '.join(r.get('failures', [])) or r.get('reason', 'unavailable')}."
            )
    lines += [
        "",
        "## Timing and usage",
        "",
        "```json",
        json.dumps(report["summary"], indent=2),
        "```",
        "",
        "Timing percentiles use nearest rank; median uses the arithmetic midpoint.",
        "Tool timing includes service validation and IO; it is not pure provider latency.",
        "Offline results assess fixtures/Mock behavior, not production model accuracy.",
        "Extraction evaluates initial inputs only; workflow mode evaluates scripted scenarios.",
        "Blocked/skipped cases are not successful. No cost or generalization claim.",
        "",
    ]
    return "\n".join(lines)


async def run(args: argparse.Namespace) -> int:
    validate_options(args)
    dataset_bytes = args.dataset.read_bytes()
    dataset_hash = hashlib.sha256(dataset_bytes).hexdigest()
    all_cases = parse(dataset_bytes.decode())
    selected = [
        c
        for c in all_cases
        if (not args.category or c.category == args.category)
        and (not args.case_id or c.id == args.case_id)
    ][: args.max_cases]
    if not selected:
        raise ValueError("No evaluation cases match the selection.")
    cases = selected * args.repeat
    started = datetime.now(UTC)
    run_id = str(uuid4())
    budget = Budget(args.max_requests)
    live = model() if args.mode != "offline" else None
    wire_requests = 0
    if live:

        async def count_request(request: Any) -> None:
            nonlocal wire_requests
            if wire_requests >= args.max_requests:
                raise RuntimeError("evaluation_request_budget_exhausted")
            wire_requests += 1

        live.http.event_hooks["request"] = [count_request]
    results: list[dict[str, Any]] = []
    metadata = source()
    try:
        if args.mode == "extraction":
            assert live is not None
            for case in cases:
                results.append(await extraction(case, budget, live))
        else:
            async with infrastructure() as (database, redis, settings):
                for case in cases:
                    scenario_started = time.monotonic()
                    try:
                        results.append(
                            await workflow(case, database, redis, settings, budget, live, run_id)
                        )
                    except Exception:
                        results.append(
                            {
                                "id": case.id,
                                "category": case.category,
                                "split": case.split,
                                "status": "FAIL",
                                "checks": {"workflow_execution": False},
                                "failures": ["workflow_or_provider_failure"],
                                "seconds": time.monotonic() - scenario_started,
                            }
                        )
    finally:
        if live:
            await live.close()
    report = {
        "run_id": run_id,
        "dataset_version": "scheduling-v1",
        "dataset_sha256": dataset_hash,
        **metadata,
        "mode": args.mode,
        "model": live.model if live else None,
        "clock_configuration": "per-case frozen aware clocks",
        "started_at": started.isoformat(),
        "completed_at": datetime.now(UTC).isoformat(),
        "selected_cases": len(selected),
        "dataset_cases": len(all_cases),
        "repeat": args.repeat,
        "concurrency": 1,
        "actual_requests": wire_requests,
        "request_limit": args.max_requests,
        "complete": len(results) == len(cases)
        and all(r["status"] in {"PASS", "FAIL"} for r in results),
        "coverage": dict(Counter(r["category"] for r in results)),
        "summary": summarize(results, workflow=args.mode != "extraction"),
        "splits": {
            split: summarize(
                [r for r in results if r["split"] == split], workflow=args.mode != "extraction"
            )
            for split in sorted({r["split"] for r in results})
        },
        "results": results,
    }
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "results.json").write_text(json.dumps(report, indent=2) + "\n")
    (args.output / "results.md").write_text(markdown(report))
    print(
        json.dumps({"mode": args.mode, "requests": wire_requests, **report["summary"]["outcomes"]})
    )
    return 0 if all(r["status"] == "PASS" for r in results) else 1


def main() -> int:
    args = parser().parse_args()
    try:
        if args.validate:
            print(validate_cli(args.dataset))
            return 0
        return asyncio.run(run(args))
    except Exception:
        print(
            json.dumps(
                {
                    "status": "BLOCKED",
                    "error": "evaluation_configuration_or_infrastructure_unavailable",
                }
            )
        )
        return 2
