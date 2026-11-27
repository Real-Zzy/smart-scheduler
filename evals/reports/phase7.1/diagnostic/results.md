# Agent Evaluation Results

Mode: extraction. Dataset: scheduling-v1.
Model: gpt-5.4-mini. Run: 49ebadf7-0653-4209-944d-e0a6ab1cc0cd.
Dataset SHA256: f5fc257aa7eb0ae1c17658624ee47e2eb5757ceba6b34c2415bb25d50997a95f.
Requests: 8 / 10. Complete selection: True.

| Metric | Passed | Applicable | Rate |
| --- | --- | --- | --- |
| decomposition | 2 | 2 | 100.00% |
| dependencies | 2 | 2 | 100.00% |
| intent | 6 | 8 | 75.00% |
| parameters | 6 | 6 | 100.00% |
| task_parameters | 2 | 2 | 100.00% |
| extraction_case_success | 6 | 8 | 75.00% |

## Coverage and outcomes

| Category | Cases |
| --- | --- |
| core | 1 |
| context | 2 |
| time | 3 |
| planning | 2 |

## Dataset subsets

- development: {'PASS': 6, 'FAIL': 2, 'BLOCKED': 0, 'SKIPPED': 0}.

## Failures and unavailable cases

- context-unknown-pronoun: FAIL — intent.
- plan-freed: FAIL — intent.

## Timing and usage

```json
{
  "outcomes": {
    "PASS": 6,
    "FAIL": 2,
    "BLOCKED": 0,
    "SKIPPED": 0
  },
  "metrics": {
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
    "intent": {
      "passed": 6,
      "applicable": 8,
      "rate": 0.75
    },
    "parameters": {
      "passed": 6,
      "applicable": 6,
      "rate": 1.0
    },
    "task_parameters": {
      "passed": 2,
      "applicable": 2,
      "rate": 1.0
    },
    "extraction_case_success": {
      "passed": 6,
      "applicable": 8,
      "rate": 0.75
    }
  },
  "safety_audited_cases": 0,
  "unauthorized_mutations": 0,
  "duplicate_dispatches": 0,
  "provider_failures": 0,
  "provider_failure_denominator": 8,
  "provider_error_cases": 0,
  "provider_case_failure_rate": 0.0,
  "scenario_seconds": {
    "n": 8,
    "mean": 1.7928720157506177,
    "median": 1.6223716874956153,
    "p50": 1.6176470420323312,
    "p95": 2.860820582951419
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
    "n": 0,
    "mean": null,
    "median": null,
    "p50": null,
    "p95": null
  },
  "inference_seconds": {
    "n": 8,
    "mean": 1.7905934325244743,
    "median": 1.6155578960315324,
    "p50": 1.6068342920625582,
    "p95": 2.859642625087872
  },
  "tool_milliseconds": {
    "n": 0,
    "mean": null,
    "median": null,
    "p50": null,
    "p95": null
  },
  "input_tokens": 18987,
  "output_tokens": 1706
}
```

Timing percentiles use nearest rank; median uses the arithmetic midpoint.
Tool timing includes service validation and IO; it is not pure provider latency.
Offline results assess fixtures/Mock behavior, not production model accuracy.
Extraction evaluates initial inputs only; workflow mode evaluates scripted scenarios.
Blocked/skipped cases are not successful. No cost or generalization claim.
