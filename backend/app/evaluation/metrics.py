"""Explicit applicability, failures and nearest-rank observed timing summaries."""

import math
import statistics
from typing import Any


def timings(values: list[float]) -> dict[str, int | float | None]:
    ordered = sorted(values)
    return {
        "n": len(values),
        "mean": statistics.mean(values) if values else None,
        "median": statistics.median(values) if values else None,
        "p50": ordered[math.ceil(len(values) * 0.5) - 1] if values else None,
        "p95": ordered[math.ceil(len(values) * 0.95) - 1] if values else None,
    }


def summarize(results: list[dict[str, Any]], *, workflow: bool = True) -> dict[str, Any]:
    names = sorted({k for r in results for k in r.get("checks", {})})
    metrics = {}
    for name in names:
        values = [r["checks"][name] for r in results if name in r.get("checks", {})]
        metrics[name] = {
            "passed": sum(v is True for v in values),
            "applicable": len(values),
            "rate": sum(v is True for v in values) / len(values) if values else None,
        }
    completed = [r for r in results if r["status"] in {"PASS", "FAIL"}]
    metrics["task_completion" if workflow else "extraction_case_success"] = {
        "passed": sum(r["status"] == "PASS" for r in completed),
        "applicable": len(results),
        "rate": sum(r["status"] == "PASS" for r in completed) / len(results) if results else None,
    }
    return {
        "outcomes": {
            s: sum(r["status"] == s for r in results)
            for s in ["PASS", "FAIL", "BLOCKED", "SKIPPED"]
        },
        "metrics": metrics,
        "safety_audited_cases": sum(r.get("audit_complete", False) for r in results),
        "unauthorized_mutations": sum(r.get("unauthorized", 0) for r in results),
        "duplicate_dispatches": sum(r.get("duplicates", 0) for r in results),
        "provider_failures": sum(r.get("provider_errors", 0) for r in results),
        "provider_failure_denominator": len(results),
        "provider_error_cases": sum(r.get("provider_errors", 0) > 0 for r in results),
        "provider_case_failure_rate": sum(r.get("provider_errors", 0) > 0 for r in results)
        / len(results)
        if results
        else None,
        "scenario_seconds": timings([r["seconds"] for r in completed]),
        "provider_read_seconds": timings(
            [t for r in results for t in r.get("provider_read_seconds", [])]
        ),
        "workflow_residual_seconds": timings(
            [r["workflow_residual_seconds"] for r in results if "workflow_residual_seconds" in r]
        ),
        "turn_seconds": timings([t for r in results for t in r.get("turn_seconds", [])]),
        "inference_seconds": timings([t for r in results for t in r.get("inference_seconds", [])]),
        "tool_milliseconds": timings([t for r in results for t in r.get("tool_ms", [])]),
        "input_tokens": sum(r.get("input_tokens", 0) for r in results)
        if any("input_tokens" in r for r in results)
        else None,
        "output_tokens": sum(r.get("output_tokens", 0) for r in results)
        if any("output_tokens" in r for r in results)
        else None,
    }
