# Agent Evaluation Results

Mode: workflow. Dataset: scheduling-v1.
Model: gpt-5.4-mini. Run: 40abf0d9-9282-4fb3-b787-b9db7730ee6f.
Dataset SHA256: 30241b4604210ecc9babed9fb068782d0c803005e3d23198a8e851802cae3933.
Requests: 2 / 3. Complete selection: True.

| Metric | Passed | Applicable | Rate |
| --- | --- | --- | --- |
| booking_state | 1 | 1 | 100.00% |
| clarification | 1 | 1 | 100.00% |
| confirmation_compliance | 1 | 1 | 100.00% |
| dispatch_count | 1 | 1 | 100.00% |
| intent | 1 | 1 | 100.00% |
| parameters | 1 | 1 | 100.00% |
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
    "intent": {
      "passed": 1,
      "applicable": 1,
      "rate": 1.0
    },
    "parameters": {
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
    "mean": 4.672002250095829,
    "median": 4.672002250095829,
    "p50": 4.672002250095829,
    "p95": 4.672002250095829
  },
  "provider_read_seconds": {
    "n": 21,
    "mean": 0.006232900700221459,
    "median": 2.545793540775776e-05,
    "p50": 2.545793540775776e-05,
    "p95": 0.005233249976299703
  },
  "workflow_residual_seconds": {
    "n": 1,
    "mean": 1.3647420014021918,
    "median": 1.3647420014021918,
    "p50": 1.3647420014021918,
    "p95": 1.3647420014021918
  },
  "turn_seconds": {
    "n": 3,
    "mean": 1.5306836247133713,
    "median": 1.977735416032374,
    "p50": 1.977735416032374,
    "p95": 2.2315805830294266
  },
  "inference_seconds": {
    "n": 2,
    "mean": 1.5482089790166356,
    "median": 1.5482089790166356,
    "p50": 1.262504457961768,
    "p95": 1.8339135000715032
  },
  "tool_milliseconds": {
    "n": 4,
    "mean": 96.36075,
    "median": 92.75450000000001,
    "p50": 62.5,
    "p95": 199.513
  },
  "input_tokens": 4912,
  "output_tokens": 262
}
```

Timing percentiles use nearest rank; median uses the arithmetic midpoint.
Tool timing includes service validation and IO; it is not pure provider latency.
Offline results assess fixtures/Mock behavior, not production model accuracy.
Extraction evaluates initial inputs only; workflow mode evaluates scripted scenarios.
Blocked/skipped cases are not successful. No cost or generalization claim.
