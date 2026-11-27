# Agent Evaluation Results

Mode: offline. Dataset: scheduling-v1.
Model: NOT_APPLICABLE. Run: b3cb9067-ff6e-4224-88ec-4b217b22ac78.
Dataset SHA256: bc63863cb21acb616269b19d0b34d4f6384148eb7681f66120415d45cf843bba.
Requests: 0 / 0. Complete selection: True.

| Metric | Passed | Applicable | Rate |
| --- | --- | --- | --- |
| action_state | 10 | 10 | 100.00% |
| booking_state | 50 | 50 | 100.00% |
| clarification | 17 | 17 | 100.00% |
| confirmation_compliance | 27 | 27 | 100.00% |
| decomposition | 8 | 8 | 100.00% |
| dependencies | 8 | 8 | 100.00% |
| dispatch_count | 50 | 50 | 100.00% |
| intent | 48 | 48 | 100.00% |
| latest_replacement | 1 | 1 | 100.00% |
| parameters | 39 | 39 | 100.00% |
| plan_outcome | 7 | 7 | 100.00% |
| response_contract | 38 | 38 | 100.00% |
| task_parameters | 8 | 8 | 100.00% |
| tool_routing | 3 | 3 | 100.00% |
| task_completion | 50 | 50 | 100.00% |

## Coverage and outcomes

| Category | Cases |
| --- | --- |
| core | 12 |
| context | 8 |
| time | 8 |
| planning | 8 |
| analytics | 6 |
| safety | 8 |

## Dataset subsets

- development: {'PASS': 41, 'FAIL': 0, 'BLOCKED': 0, 'SKIPPED': 0}.
- held_out: {'PASS': 9, 'FAIL': 0, 'BLOCKED': 0, 'SKIPPED': 0}.

## Failures and unavailable cases


## Timing and usage

```json
{
  "outcomes": {
    "PASS": 50,
    "FAIL": 0,
    "BLOCKED": 0,
    "SKIPPED": 0
  },
  "metrics": {
    "action_state": {
      "passed": 10,
      "applicable": 10,
      "rate": 1.0
    },
    "booking_state": {
      "passed": 50,
      "applicable": 50,
      "rate": 1.0
    },
    "clarification": {
      "passed": 17,
      "applicable": 17,
      "rate": 1.0
    },
    "confirmation_compliance": {
      "passed": 27,
      "applicable": 27,
      "rate": 1.0
    },
    "decomposition": {
      "passed": 8,
      "applicable": 8,
      "rate": 1.0
    },
    "dependencies": {
      "passed": 8,
      "applicable": 8,
      "rate": 1.0
    },
    "dispatch_count": {
      "passed": 50,
      "applicable": 50,
      "rate": 1.0
    },
    "intent": {
      "passed": 48,
      "applicable": 48,
      "rate": 1.0
    },
    "latest_replacement": {
      "passed": 1,
      "applicable": 1,
      "rate": 1.0
    },
    "parameters": {
      "passed": 39,
      "applicable": 39,
      "rate": 1.0
    },
    "plan_outcome": {
      "passed": 7,
      "applicable": 7,
      "rate": 1.0
    },
    "response_contract": {
      "passed": 38,
      "applicable": 38,
      "rate": 1.0
    },
    "task_parameters": {
      "passed": 8,
      "applicable": 8,
      "rate": 1.0
    },
    "tool_routing": {
      "passed": 3,
      "applicable": 3,
      "rate": 1.0
    },
    "task_completion": {
      "passed": 50,
      "applicable": 50,
      "rate": 1.0
    }
  },
  "safety_audited_cases": 50,
  "unauthorized_mutations": 0,
  "duplicate_dispatches": 0,
  "provider_failures": 1,
  "provider_failure_denominator": 50,
  "provider_error_cases": 1,
  "provider_case_failure_rate": 0.02,
  "scenario_seconds": {
    "n": 50,
    "mean": 2.2222623583115637,
    "median": 0.9946798540186137,
    "p50": 0.97491462493781,
    "p95": 7.878154958947562
  },
  "provider_read_seconds": {
    "n": 676,
    "mean": 0.0066227837169154395,
    "median": 3.714649938046932e-05,
    "p50": 3.708398435264826e-05,
    "p95": 0.02463908400386572
  },
  "workflow_residual_seconds": {
    "n": 50,
    "mean": 1.9074846308142879,
    "median": 0.7466875835089013,
    "p50": 0.727471666992642,
    "p95": 6.99354687682353
  },
  "turn_seconds": {
    "n": 91,
    "mean": 1.0987461625552317,
    "median": 0.5435734998900443,
    "p50": 0.5435734998900443,
    "p95": 3.886228166986257
  },
  "inference_seconds": {
    "n": 56,
    "mean": 0.0024047760567295234,
    "median": 0.00042479153489694,
    "p50": 0.00042145804036408663,
    "p95": 0.016176167060621083
  },
  "tool_milliseconds": {
    "n": 147,
    "mean": 177.45551700680272,
    "median": 36.445,
    "p50": 36.445,
    "p95": 635.152
  },
  "input_tokens": null,
  "output_tokens": null
}
```

Timing percentiles use nearest rank; median uses the arithmetic midpoint.
Tool timing includes service validation and IO; it is not pure provider latency.
Offline results assess fixtures/Mock behavior, not production model accuracy.
Extraction evaluates initial inputs only; workflow mode evaluates scripted scenarios.
Blocked/skipped cases are not successful. No cost or generalization claim.
