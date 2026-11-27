# Agent Evaluation Results

Mode: offline. Dataset: scheduling-v1.
Model: NOT_APPLICABLE. Run: ce980287-c2fe-4453-89ed-8e6ed9ac2b17.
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
    "mean": 0.2592310683894902,
    "median": 0.1982667704578489,
    "p50": 0.1885813329135999,
    "p95": 0.8113312090281397
  },
  "provider_read_seconds": {
    "n": 676,
    "mean": 0.0005285988529777628,
    "median": 1.4457968063652515e-05,
    "p50": 1.4457968063652515e-05,
    "p95": 0.0027481659781187773
  },
  "workflow_residual_seconds": {
    "n": 50,
    "mean": 0.2314223718061112,
    "median": 0.1777370634372346,
    "p50": 0.1708327499218285,
    "p95": 0.7714197116438299
  },
  "turn_seconds": {
    "n": 91,
    "mean": 0.13118843860402293,
    "median": 0.09531324997078627,
    "p50": 0.09531324997078627,
    "p95": 0.3481972919544205
  },
  "inference_seconds": {
    "n": 56,
    "mean": 0.00017315175084929381,
    "median": 0.00010785448830574751,
    "p50": 0.00010750000365078449,
    "p95": 0.00039829197339713573
  },
  "tool_milliseconds": {
    "n": 147,
    "mean": 17.363455782312926,
    "median": 3.312,
    "p50": 3.312,
    "p95": 66.504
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
