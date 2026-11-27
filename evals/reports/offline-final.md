# Agent Evaluation Results

Mode: offline. Dataset: scheduling-v1.
Model: NOT_APPLICABLE. Run: dd30ee71-542d-4e8a-a620-c7cb9b1b2c4a.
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

- held_out: {'PASS': 9, 'FAIL': 0, 'BLOCKED': 0, 'SKIPPED': 0}.
- development: {'PASS': 41, 'FAIL': 0, 'BLOCKED': 0, 'SKIPPED': 0}.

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
    "mean": 0.5215265016281045,
    "median": 0.3071261869627051,
    "p50": 0.30511883297003806,
    "p95": 1.9440993750467896
  },
  "provider_read_seconds": {
    "n": 676,
    "mean": 0.0013331580652577043,
    "median": 1.7874990589916706e-05,
    "p50": 1.7832964658737183e-05,
    "p95": 0.00824799994006753
  },
  "workflow_residual_seconds": {
    "n": 50,
    "mean": 0.4590230561955832,
    "median": 0.2574563118396327,
    "p50": 0.25441349809989333,
    "p95": 1.8143897486152127
  },
  "turn_seconds": {
    "n": 91,
    "mean": 0.2623375004136955,
    "median": 0.2296853750012815,
    "p50": 0.2296853750012815,
    "p95": 0.6357427909970284
  },
  "inference_seconds": {
    "n": 59,
    "mean": 0.00034482840259196393,
    "median": 0.0001865830272436142,
    "p50": 0.0001865830272436142,
    "p95": 0.0011813329765573144
  },
  "tool_milliseconds": {
    "n": 147,
    "mean": 40.054965986394556,
    "median": 11.726,
    "p50": 11.726,
    "p95": 165.193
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
