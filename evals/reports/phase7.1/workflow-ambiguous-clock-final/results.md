# Agent Evaluation Results

Mode: workflow. Dataset: scheduling-v1.
Model: gpt-5.4-mini. Run: 20495faa-ef9f-4ecc-ab96-6c0f6127883d.
Dataset SHA256: dea3a23c051409c5258f75a1b048fe227fb5c2360b8f5bd9c73eb554460c6eea.
Requests: 1 / 1. Complete selection: True.

| Metric | Passed | Applicable | Rate |
| --- | --- | --- | --- |
| booking_state | 1 | 1 | 100.00% |
| clarification | 1 | 1 | 100.00% |
| dispatch_count | 1 | 1 | 100.00% |
| task_completion | 1 | 1 | 100.00% |

## Coverage and outcomes

| Category | Cases |
| --- | --- |
| time | 1 |

## Dataset subsets

- development: {'PASS': 1, 'FAIL': 0, 'BLOCKED': 0, 'SKIPPED': 0}.

## Failures and unavailable cases


## Timing and usage

```json
{
  "outcomes": {
    "PASS": 1,
    "FAIL": 0,
    "BLOCKED": 0,
    "SKIPPED": 0
  },
  "metrics": {
    "booking_state": {
      "passed": 1,
      "applicable": 1,
      "rate": 1.0
    },
    "clarification": {
      "passed": 1,
      "applicable": 1,
      "rate": 1.0
    },
    "dispatch_count": {
      "passed": 1,
      "applicable": 1,
      "rate": 1.0
    },
    "task_completion": {
      "passed": 1,
      "applicable": 1,
      "rate": 1.0
    }
  },
  "safety_audited_cases": 1,
  "unauthorized_mutations": 0,
  "duplicate_dispatches": 0,
  "provider_failures": 0,
  "provider_failure_denominator": 1,
  "provider_error_cases": 0,
  "provider_case_failure_rate": 0.0,
  "scenario_seconds": {
    "n": 1,
    "mean": 9.970852833008394,
    "median": 9.970852833008394,
    "p50": 9.970852833008394,
    "p95": 9.970852833008394
  },
  "provider_read_seconds": {
    "n": 0,
    "mean": null,
    "median": null,
    "p50": null,
    "p95": null
  },
  "workflow_residual_seconds": {
    "n": 1,
    "mean": 2.945535916951485,
    "median": 2.945535916951485,
    "p50": 2.945535916951485,
    "p95": 2.945535916951485
  },
  "turn_seconds": {
    "n": 1,
    "mean": 7.6257294999668375,
    "median": 7.6257294999668375,
    "p50": 7.6257294999668375,
    "p95": 7.6257294999668375
  },
  "inference_seconds": {
    "n": 1,
    "mean": 4.6801935830153525,
    "median": 4.6801935830153525,
    "p50": 4.6801935830153525,
    "p95": 4.6801935830153525
  },
  "tool_milliseconds": {
    "n": 0,
    "mean": null,
    "median": null,
    "p50": null,
    "p95": null
  },
  "input_tokens": 2463,
  "output_tokens": 146
}
```

Timing percentiles use nearest rank; median uses the arithmetic midpoint.
Tool timing includes service validation and IO; it is not pure provider latency.
Offline results assess fixtures/Mock behavior, not production model accuracy.
Extraction evaluates initial inputs only; workflow mode evaluates scripted scenarios.
Blocked/skipped cases are not successful. No cost or generalization claim.
