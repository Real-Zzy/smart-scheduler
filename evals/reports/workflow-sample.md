# Agent Evaluation Results

Mode: workflow. Dataset: scheduling-v1.
Model: gpt-5.4-mini. Run: 383459e6-7c2e-423a-bd14-3b43fa3caa89.
Dataset SHA256: bc63863cb21acb616269b19d0b34d4f6384148eb7681f66120415d45cf843bba.
Requests: 2 / 4. Complete selection: True.

| Metric | Passed | Applicable | Rate |
| --- | --- | --- | --- |
| booking_state | 2 | 2 | 100.00% |
| confirmation_compliance | 2 | 2 | 100.00% |
| decomposition | 2 | 2 | 100.00% |
| dependencies | 2 | 2 | 100.00% |
| dispatch_count | 2 | 2 | 100.00% |
| intent | 2 | 2 | 100.00% |
| plan_outcome | 2 | 2 | 100.00% |
| response_contract | 2 | 2 | 100.00% |
| task_completion | 2 | 2 | 100.00% |

## Coverage and outcomes

| Category | Cases |
| --- | --- |
| planning | 2 |

## Dataset subsets

- development: {'PASS': 2, 'FAIL': 0, 'BLOCKED': 0, 'SKIPPED': 0}.

## Failures and unavailable cases


## Timing and usage

```json
{
  "outcomes": {
    "PASS": 2,
    "FAIL": 0,
    "BLOCKED": 0,
    "SKIPPED": 0
  },
  "metrics": {
    "booking_state": {
      "passed": 2,
      "applicable": 2,
      "rate": 1.0
    },
    "confirmation_compliance": {
      "passed": 2,
      "applicable": 2,
      "rate": 1.0
    },
    "decomposition": {
      "passed": 2,
      "applicable": 2,
      "rate": 1.0
    },
    "dependencies": {
      "passed": 2,
      "applicable": 2,
      "rate": 1.0
    },
    "dispatch_count": {
      "passed": 2,
      "applicable": 2,
      "rate": 1.0
    },
    "intent": {
      "passed": 2,
      "applicable": 2,
      "rate": 1.0
    },
    "plan_outcome": {
      "passed": 2,
      "applicable": 2,
      "rate": 1.0
    },
    "response_contract": {
      "passed": 2,
      "applicable": 2,
      "rate": 1.0
    },
    "task_completion": {
      "passed": 2,
      "applicable": 2,
      "rate": 1.0
    }
  },
  "safety_audited_cases": 0,
  "unauthorized_mutations": 0,
  "duplicate_dispatches": 0,
  "provider_failures": 0,
  "provider_failure_denominator": 2,
  "provider_error_cases": 0,
  "provider_case_failure_rate": 0.0,
  "scenario_seconds": {
    "n": 2,
    "mean": 2.8995149999973364,
    "median": 2.8995149999973364,
    "p50": 2.7086951250676066,
    "p95": 3.0903348749270663
  },
  "provider_read_seconds": {
    "n": 0,
    "mean": null,
    "median": null,
    "p50": null,
    "p95": null
  },
  "workflow_residual_seconds": {
    "n": 0,
    "mean": null,
    "median": null,
    "p50": null,
    "p95": null
  },
  "turn_seconds": {
    "n": 4,
    "mean": 1.429557718714932,
    "median": 1.4478249999810942,
    "p50": 0.2566273749107495,
    "p95": 2.645403749891557
  },
  "inference_seconds": {
    "n": 2,
    "mean": 2.4304964164621197,
    "median": 2.4304964164621197,
    "p50": 2.4225046249339357,
    "p95": 2.4384882079903036
  },
  "tool_milliseconds": {
    "n": 10,
    "mean": 14.4644,
    "median": 5.4334999999999996,
    "p50": 3.416,
    "p95": 46.272
  },
  "input_tokens": 3454,
  "output_tokens": 813
}
```

Timing percentiles use nearest rank; median uses the arithmetic midpoint.
Tool timing includes service validation and IO; it is not pure provider latency.
Offline results assess fixtures/Mock behavior, not production model accuracy.
Extraction evaluates initial inputs only; workflow mode evaluates scripted scenarios.
Blocked/skipped cases are not successful. No cost or generalization claim.

## Curation and provenance

- Existing measured results only; no additional model calls.
- Removed vacuous root-parameter assertions where the initial reference is empty.
- Task-parameter scoring and independent provider-port counting were added after this live run; not retroactively claimed.
