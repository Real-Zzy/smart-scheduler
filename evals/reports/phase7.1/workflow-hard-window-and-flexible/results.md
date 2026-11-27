# Agent Evaluation Results

Mode: workflow. Dataset: scheduling-v1.
Model: gpt-5.4-mini. Run: a2fb417e-de1e-4620-b3ce-235fe874bba4.
Dataset SHA256: b66016234e41b494368155ce4f4c825e054631c7090e3e4e97061cc5b056d404.
Requests: 2 / 4. Complete selection: True.

| Metric | Passed | Applicable | Rate |
| --- | --- | --- | --- |
| booking_state | 1 | 1 | 100.00% |
| clarification | 1 | 1 | 100.00% |
| confirmation_compliance | 1 | 1 | 100.00% |
| dispatch_count | 1 | 1 | 100.00% |
| response_contract | 1 | 1 | 100.00% |
| task_completion | 1 | 1 | 100.00% |

## Coverage and outcomes

| Category | Cases |
| --- | --- |
| analytics | 1 |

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
    "mean": 6.108353707939386,
    "median": 6.108353707939386,
    "p50": 6.108353707939386,
    "p95": 6.108353707939386
  },
  "provider_read_seconds": {
    "n": 42,
    "mean": 0.0041622986484851155,
    "median": 4.3291482143104076e-05,
    "p50": 4.0665967389941216e-05,
    "p95": 0.03483808401506394
  },
  "workflow_residual_seconds": {
    "n": 1,
    "mean": 1.7346865830477327,
    "median": 1.7346865830477327,
    "p50": 1.7346865830477327,
    "p95": 1.7346865830477327
  },
  "turn_seconds": {
    "n": 5,
    "mean": 1.1927608668338507,
    "median": 0.3979601670289412,
    "p50": 0.3979601670289412,
    "p95": 2.7385588750476018
  },
  "inference_seconds": {
    "n": 2,
    "mean": 2.027150603942573,
    "median": 2.027150603942573,
    "p50": 1.8063327498966828,
    "p95": 2.2479684579884633
  },
  "tool_milliseconds": {
    "n": 10,
    "mean": 30.7699,
    "median": 12.3705,
    "p50": 10.084,
    "p95": 114.017
  },
  "input_tokens": 4929,
  "output_tokens": 293
}
```

Timing percentiles use nearest rank; median uses the arithmetic midpoint.
Tool timing includes service validation and IO; it is not pure provider latency.
Offline results assess fixtures/Mock behavior, not production model accuracy.
Extraction evaluates initial inputs only; workflow mode evaluates scripted scenarios.
Blocked/skipped cases are not successful. No cost or generalization claim.
