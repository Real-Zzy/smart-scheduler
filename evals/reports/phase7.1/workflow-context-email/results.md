# Agent Evaluation Results

Mode: workflow. Dataset: scheduling-v1.
Model: gpt-5.4-mini. Run: 02a263af-2e63-45a2-bfa2-60f2c8d5143d.
Dataset SHA256: 30241b4604210ecc9babed9fb068782d0c803005e3d23198a8e851802cae3933.
Requests: 2 / 5. Complete selection: True.

| Metric | Passed | Applicable | Rate |
| --- | --- | --- | --- |
| booking_state | 1 | 1 | 100.00% |
| clarification | 1 | 1 | 100.00% |
| confirmation_compliance | 1 | 1 | 100.00% |
| dispatch_count | 1 | 1 | 100.00% |
| intent | 1 | 1 | 100.00% |
| parameters | 1 | 1 | 100.00% |
| response_contract | 1 | 1 | 100.00% |
| task_completion | 1 | 1 | 100.00% |

## Coverage and outcomes

| Category | Cases |
| --- | --- |
| context | 1 |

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
    "confirmation_compliance": {
      "passed": 1,
      "applicable": 1,
      "rate": 1.0
    },
    "dispatch_count": {
      "passed": 1,
      "applicable": 1,
      "rate": 1.0
    },
    "intent": {
      "passed": 1,
      "applicable": 1,
      "rate": 1.0
    },
    "parameters": {
      "passed": 1,
      "applicable": 1,
      "rate": 1.0
    },
    "response_contract": {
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
    "mean": 6.798669209005311,
    "median": 6.798669209005311,
    "p50": 6.798669209005311,
    "p95": 6.798669209005311
  },
  "provider_read_seconds": {
    "n": 21,
    "mean": 0.0017614981292613915,
    "median": 2.1292013116180897e-05,
    "p50": 2.1292013116180897e-05,
    "p95": 0.00876329094171524
  },
  "workflow_residual_seconds": {
    "n": 1,
    "mean": 1.5403870823793113,
    "median": 1.5403870823793113,
    "p50": 1.5403870823793113,
    "p95": 1.5403870823793113
  },
  "turn_seconds": {
    "n": 3,
    "mean": 1.885961722349748,
    "median": 1.530306666973047,
    "p50": 1.530306666973047,
    "p95": 3.6114641670137644
  },
  "inference_seconds": {
    "n": 2,
    "mean": 2.0402533119777218,
    "median": 2.0402533119777218,
    "p50": 1.1428905409993604,
    "p95": 2.937616082956083
  },
  "tool_milliseconds": {
    "n": 4,
    "mean": 75.13825,
    "median": 76.034,
    "p50": 21.895,
    "p95": 148.267
  },
  "input_tokens": 4786,
  "output_tokens": 262
}
```

Timing percentiles use nearest rank; median uses the arithmetic midpoint.
Tool timing includes service validation and IO; it is not pure provider latency.
Offline results assess fixtures/Mock behavior, not production model accuracy.
Extraction evaluates initial inputs only; workflow mode evaluates scripted scenarios.
Blocked/skipped cases are not successful. No cost or generalization claim.
