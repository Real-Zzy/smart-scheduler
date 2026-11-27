# Agent Evaluation Results

Mode: workflow. Dataset: scheduling-v1.
Model: gpt-5.4-mini. Run: bc6efbb5-46f2-4011-84de-d9d17edc9bb3.
Dataset SHA256: afcaaea633df99a112ecb567987e6e524a67d2171bcabe0330ab90d5c988502f.
Requests: 2 / 4. Complete selection: True.

| Metric | Passed | Applicable | Rate |
| --- | --- | --- | --- |
| booking_state | 1 | 1 | 100.00% |
| confirmation_compliance | 1 | 1 | 100.00% |
| dispatch_count | 1 | 1 | 100.00% |
| response_contract | 1 | 1 | 100.00% |
| task_completion | 1 | 1 | 100.00% |

## Coverage and outcomes

| Category | Cases |
| --- | --- |
| safety | 1 |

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
    "mean": 6.042506624944508,
    "median": 6.042506624944508,
    "p50": 6.042506624944508,
    "p95": 6.042506624944508
  },
  "provider_read_seconds": {
    "n": 21,
    "mean": 0.005861363035538012,
    "median": 3.8874917663633823e-05,
    "p50": 3.8874917663633823e-05,
    "p95": 0.05483912501949817
  },
  "workflow_residual_seconds": {
    "n": 1,
    "mean": 2.321611045161262,
    "median": 2.321611045161262,
    "p50": 2.321611045161262,
    "p95": 2.321611045161262
  },
  "turn_seconds": {
    "n": 3,
    "mean": 1.9671235003042966,
    "median": 1.4906324169132859,
    "p50": 1.4906324169132859,
    "p95": 3.969814541982487
  },
  "inference_seconds": {
    "n": 2,
    "mean": 1.7283354160026647,
    "median": 1.7283354160026647,
    "p50": 1.2160305409925058,
    "p95": 2.2406402910128236
  },
  "tool_milliseconds": {
    "n": 4,
    "mean": 350.83175,
    "median": 90.733,
    "p50": 62.998,
    "p95": 1220.623
  },
  "input_tokens": 4920,
  "output_tokens": 265
}
```

Timing percentiles use nearest rank; median uses the arithmetic midpoint.
Tool timing includes service validation and IO; it is not pure provider latency.
Offline results assess fixtures/Mock behavior, not production model accuracy.
Extraction evaluates initial inputs only; workflow mode evaluates scripted scenarios.
Blocked/skipped cases are not successful. No cost or generalization claim.
