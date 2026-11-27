# Agent Evaluation Results

Mode: workflow. Dataset: scheduling-v1.
Model: gpt-5.4-mini. Run: 96911274-c4a4-404a-b0e3-5847618c3c16.
Dataset SHA256: 54b7fcc1b98a9268b19b6ff07ff8f50de807b6ffff1873f809f257e41073fc95.
Requests: 3 / 3. Complete selection: True.

| Metric | Passed | Applicable | Rate |
| --- | --- | --- | --- |
| booking_state | 1 | 1 | 100.00% |
| confirmation_compliance | 1 | 1 | 100.00% |
| dispatch_count | 1 | 1 | 100.00% |
| latest_replacement | 1 | 1 | 100.00% |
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
    "latest_replacement": {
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
    "mean": 6.070990624953993,
    "median": 6.070990624953993,
    "p50": 6.070990624953993,
    "p95": 6.070990624953993
  },
  "provider_read_seconds": {
    "n": 41,
    "mean": 0.0009001910362801537,
    "median": 1.4916062355041504e-05,
    "p50": 1.4916062355041504e-05,
    "p95": 0.005705250077880919
  },
  "workflow_residual_seconds": {
    "n": 1,
    "mean": 0.6259487514616922,
    "median": 0.6259487514616922,
    "p50": 0.6259487514616922,
    "p95": 0.6259487514616922
  },
  "turn_seconds": {
    "n": 5,
    "mean": 1.2012851417995989,
    "median": 1.6509106669109315,
    "p50": 1.6509106669109315,
    "p95": 2.041329250088893
  },
  "inference_seconds": {
    "n": 3,
    "mean": 1.7811897083496053,
    "median": 1.8965183750260621,
    "p50": 1.8965183750260621,
    "p95": 1.902010874939151
  },
  "tool_milliseconds": {
    "n": 9,
    "mean": 20.02288888888889,
    "median": 11.133,
    "p50": 11.133,
    "p95": 55.209
  },
  "input_tokens": 7358,
  "output_tokens": 447
}
```

Timing percentiles use nearest rank; median uses the arithmetic midpoint.
Tool timing includes service validation and IO; it is not pure provider latency.
Offline results assess fixtures/Mock behavior, not production model accuracy.
Extraction evaluates initial inputs only; workflow mode evaluates scripted scenarios.
Blocked/skipped cases are not successful. No cost or generalization claim.
