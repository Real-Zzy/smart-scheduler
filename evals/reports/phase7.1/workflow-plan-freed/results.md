# Agent Evaluation Results

Mode: workflow. Dataset: scheduling-v1.
Model: gpt-5.4-mini. Run: bf65b4c5-cb5e-4a49-9e8d-da1862b09256.
Dataset SHA256: 55869bcd26ddcb5b7e40ba65db9088d46c90c1b7305d2f750298ac8de71cdc10.
Requests: 1 / 5. Complete selection: True.

| Metric | Passed | Applicable | Rate |
| --- | --- | --- | --- |
| booking_state | 1 | 1 | 100.00% |
| confirmation_compliance | 1 | 1 | 100.00% |
| decomposition | 1 | 1 | 100.00% |
| dependencies | 1 | 1 | 100.00% |
| dispatch_count | 1 | 1 | 100.00% |
| intent | 1 | 1 | 100.00% |
| plan_outcome | 1 | 1 | 100.00% |
| response_contract | 1 | 1 | 100.00% |
| task_parameters | 1 | 1 | 100.00% |
| task_completion | 1 | 1 | 100.00% |

## Coverage and outcomes

| Category | Cases |
| --- | --- |
| planning | 1 |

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
      "passed": 1,
      "applicable": 1,
      "rate": 1.0
    },
    "intent": {
      "passed": 1,
      "applicable": 1,
      "rate": 1.0
    },
    "plan_outcome": {
      "passed": 1,
      "applicable": 1,
      "rate": 1.0
    },
    "response_contract": {
      "passed": 1,
      "applicable": 1,
      "rate": 1.0
    },
    "task_parameters": {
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
    "mean": 3.6930710839806125,
    "median": 3.6930710839806125,
    "p50": 3.6930710839806125,
    "p95": 3.6930710839806125
  },
  "provider_read_seconds": {
    "n": 37,
    "mean": 0.0009076137857108906,
    "median": 1.6749952919781208e-05,
    "p50": 1.6749952919781208e-05,
    "p95": 0.005748833995312452
  },
  "workflow_residual_seconds": {
    "n": 1,
    "mean": 0.8507434560451657,
    "median": 0.8507434560451657,
    "p50": 0.8507434560451657,
    "p95": 0.8507434560451657
  },
  "turn_seconds": {
    "n": 3,
    "mean": 1.1770036110344033,
    "median": 0.3188994590891525,
    "p50": 0.3188994590891525,
    "p95": 2.924904083018191
  },
  "inference_seconds": {
    "n": 1,
    "mean": 2.646685666986741,
    "median": 2.646685666986741,
    "p50": 2.646685666986741,
    "p95": 2.646685666986741
  },
  "tool_milliseconds": {
    "n": 8,
    "mean": 19.2035,
    "median": 19.9175,
    "p50": 15.789,
    "p95": 49.324
  },
  "input_tokens": 2471,
  "output_tokens": 395
}
```

Timing percentiles use nearest rank; median uses the arithmetic midpoint.
Tool timing includes service validation and IO; it is not pure provider latency.
Offline results assess fixtures/Mock behavior, not production model accuracy.
Extraction evaluates initial inputs only; workflow mode evaluates scripted scenarios.
Blocked/skipped cases are not successful. No cost or generalization claim.
