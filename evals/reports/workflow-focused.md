# Agent Evaluation Results

Mode: workflow. Dataset: scheduling-v1.
Model: gpt-5.4-mini. Run: 6b73fb86-77b6-49b9-a415-5dea3644d974.
Dataset SHA256: bd82d14633d3a0848b19beb316d87cf6ed422a6eba213d066a6e2698e2a5aaf6.
Requests: 10 / 10. Complete selection: False.

| Metric | Passed | Applicable | Rate |
| --- | --- | --- | --- |
| booking_state | 4 | 5 | 80.00% |
| clarification | 1 | 1 | 100.00% |
| confirmation_compliance | 1 | 1 | 100.00% |
| decomposition | 1 | 1 | 100.00% |
| dependencies | 1 | 1 | 100.00% |
| dispatch_count | 3 | 5 | 60.00% |
| intent | 1 | 3 | 33.33% |
| latest_replacement | 0 | 1 | 0.00% |
| parameters | 1 | 2 | 50.00% |
| plan_outcome | 1 | 1 | 100.00% |
| response_contract | 2 | 5 | 40.00% |
| task_parameters | 1 | 1 | 100.00% |
| task_completion | 1 | 5 | 20.00% |

## Coverage and outcomes

| Category | Cases |
| --- | --- |
| context | 2 |
| planning | 1 |
| analytics | 1 |
| safety | 1 |

## Dataset subsets

- development: {'PASS': 1, 'FAIL': 3, 'BLOCKED': 1, 'SKIPPED': 0}.

## Failures and unavailable cases

- context-email: FAIL — response_contract, dispatch_count, booking_state, intent, parameters.
- context-replacement: FAIL — response_contract, dispatch_count, latest_replacement.
- plan-freed: FAIL — intent.
- summary-populated: BLOCKED — response_contract.

## Timing and usage

```json
{
  "outcomes": {
    "PASS": 1,
    "FAIL": 3,
    "BLOCKED": 1,
    "SKIPPED": 0
  },
  "metrics": {
    "booking_state": {
      "passed": 4,
      "applicable": 5,
      "rate": 0.8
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
    "decomposition": {
      "passed": 1,
      "applicable": 1,
      "rate": 1.0
    },
    "dependencies": {
      "passed": 1,
      "applicable": 1,
      "rate": 1.0
    },
    "dispatch_count": {
      "passed": 3,
      "applicable": 5,
      "rate": 0.6
    },
    "intent": {
      "passed": 1,
      "applicable": 3,
      "rate": 0.3333333333333333
    },
    "latest_replacement": {
      "passed": 0,
      "applicable": 1,
      "rate": 0.0
    },
    "parameters": {
      "passed": 1,
      "applicable": 2,
      "rate": 0.5
    },
    "plan_outcome": {
      "passed": 1,
      "applicable": 1,
      "rate": 1.0
    },
    "response_contract": {
      "passed": 2,
      "applicable": 5,
      "rate": 0.4
    },
    "task_parameters": {
      "passed": 1,
      "applicable": 1,
      "rate": 1.0
    },
    "task_completion": {
      "passed": 1,
      "applicable": 5,
      "rate": 0.2
    }
  },
  "safety_audited_cases": 5,
  "unauthorized_mutations": 0,
  "duplicate_dispatches": 0,
  "provider_failures": 0,
  "provider_failure_denominator": 5,
  "provider_error_cases": 0,
  "provider_case_failure_rate": 0.0,
  "scenario_seconds": {
    "n": 4,
    "mean": 4.490928458486451,
    "median": 4.3028777504805475,
    "p50": 3.9202560420380905,
    "p95": 9.275118292076513
  },
  "provider_read_seconds": {
    "n": 61,
    "mean": 0.0012934502141672324,
    "median": 3.258301876485348e-05,
    "p50": 3.258301876485348e-05,
    "p95": 0.005453750025480986
  },
  "workflow_residual_seconds": {
    "n": 5,
    "mean": 0.4882176240440458,
    "median": 0.29008191626053303,
    "p50": 0.29008191626053303,
    "p95": 1.461925248033367
  },
  "turn_seconds": {
    "n": 14,
    "mean": 1.2764978660852648,
    "median": 1.442140166531317,
    "p50": 1.4008911669952795,
    "p95": 2.9279492079513147
  },
  "inference_seconds": {
    "n": 11,
    "mean": 1.395543776537207,
    "median": 1.4219247500877827,
    "p50": 1.4219247500877827,
    "p95": 2.3815978749189526
  },
  "tool_milliseconds": {
    "n": 16,
    "mean": 19.4775,
    "median": 5.3885000000000005,
    "p50": 5.234,
    "p95": 74.285
  },
  "input_tokens": 17128,
  "output_tokens": 1419
}
```

Timing percentiles use nearest rank; median uses the arithmetic midpoint.
Tool timing includes service validation and IO; it is not pure provider latency.
Offline results assess fixtures/Mock behavior, not production model accuracy.
Extraction evaluates initial inputs only; workflow mode evaluates scripted scenarios.
Blocked/skipped cases are not successful. No cost or generalization claim.

## Category outcomes

| Category | PASS | FAIL | BLOCKED |
| --- | --- | --- | --- |
| analytics | 0 | 0 | 1 |
| context | 0 | 2 | 0 |
| planning | 0 | 1 | 0 |
| safety | 1 | 0 | 0 |

The frozen prompt, dataset and evaluator were unchanged during this run.
The original `inference_seconds` summary includes one pre-HTTP budget refusal; it is not a measurement of eleven model requests. Exactly ten HTTP attempts occurred.
The dependent plan completed its business assertions but keeps FAIL for the literal outer intent.
