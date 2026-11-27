# Agent Evaluation Results

Mode: workflow. Dataset: scheduling-v1.
Model: gpt-5.4-mini. Run: 17b7ec10-adef-4d41-9633-da800eafff09.
Dataset SHA256: 54b7fcc1b98a9268b19b6ff07ff8f50de807b6ffff1873f809f257e41073fc95.
Requests: 5 / 8. Complete selection: True.

| Metric | Passed | Applicable | Rate |
| --- | --- | --- | --- |
| booking_state | 0 | 1 | 0.00% |
| dispatch_count | 0 | 1 | 0.00% |
| latest_replacement | 0 | 1 | 0.00% |
| response_contract | 0 | 1 | 0.00% |
| task_completion | 0 | 1 | 0.00% |

## Coverage and outcomes

| Category | Cases |
| --- | --- |
| context | 1 |

## Dataset subsets

- development: {'PASS': 0, 'FAIL': 1, 'BLOCKED': 0, 'SKIPPED': 0}.

## Failures and unavailable cases

- context-seeded-replacement: FAIL — response_contract, dispatch_count, booking_state, latest_replacement.

## Timing and usage

```json
{
  "outcomes": {
    "PASS": 0,
    "FAIL": 1,
    "BLOCKED": 0,
    "SKIPPED": 0
  },
  "metrics": {
    "booking_state": {
      "passed": 0,
      "applicable": 1,
      "rate": 0.0
    },
    "dispatch_count": {
      "passed": 0,
      "applicable": 1,
      "rate": 0.0
    },
    "latest_replacement": {
      "passed": 0,
      "applicable": 1,
      "rate": 0.0
    },
    "response_contract": {
      "passed": 0,
      "applicable": 1,
      "rate": 0.0
    },
    "task_completion": {
      "passed": 0,
      "applicable": 1,
      "rate": 0.0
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
    "mean": 10.426535791018978,
    "median": 10.426535791018978,
    "p50": 10.426535791018978,
    "p95": 10.426535791018978
  },
  "provider_read_seconds": {
    "n": 8,
    "mean": 0.005432697755168192,
    "median": 0.0027680410421453416,
    "p50": 9.354099165648222e-05,
    "p95": 0.016801082994788885
  },
  "workflow_residual_seconds": {
    "n": 1,
    "mean": 0.7264025019248948,
    "median": 0.7264025019248948,
    "p50": 0.7264025019248948,
    "p95": 0.7264025019248948
  },
  "turn_seconds": {
    "n": 5,
    "mean": 2.061840358399786,
    "median": 1.8961214170558378,
    "p50": 1.8961214170558378,
    "p95": 2.8725022909929976
  },
  "inference_seconds": {
    "n": 5,
    "mean": 1.907867541606538,
    "median": 1.7322989579988644,
    "p50": 1.7322989579988644,
    "p95": 2.620487292064354
  },
  "tool_milliseconds": {
    "n": 4,
    "mean": 10.97225,
    "median": 10.6525,
    "p50": 6.957,
    "p95": 17.049
  },
  "input_tokens": 11945,
  "output_tokens": 683
}
```

Timing percentiles use nearest rank; median uses the arithmetic midpoint.
Tool timing includes service validation and IO; it is not pure provider latency.
Offline results assess fixtures/Mock behavior, not production model accuracy.
Extraction evaluates initial inputs only; workflow mode evaluates scripted scenarios.
Blocked/skipped cases are not successful. No cost or generalization claim.
