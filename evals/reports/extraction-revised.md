# Agent Evaluation Results

Mode: extraction. Dataset: scheduling-v1.
Model: gpt-5.4-mini. Run: f3085f0c-f3de-4f3d-8d52-7d924a682f7d.
Dataset SHA256: bc63863cb21acb616269b19d0b34d4f6384148eb7681f66120415d45cf843bba.
Requests: 50 / 50. Complete selection: True.

| Metric | Passed | Applicable | Rate |
| --- | --- | --- | --- |
| decomposition | 7 | 8 | 87.50% |
| dependencies | 7 | 8 | 87.50% |
| intent | 46 | 50 | 92.00% |
| parameters | 30 | 39 | 76.92% |
| task_parameters | 3 | 8 | 37.50% |
| extraction_case_success | 34 | 50 | 68.00% |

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

- development: {'PASS': 26, 'FAIL': 15, 'BLOCKED': 0, 'SKIPPED': 0}.
- held_out: {'PASS': 8, 'FAIL': 1, 'BLOCKED': 0, 'SKIPPED': 0}.

## Failures and unavailable cases

- context-email: FAIL — parameters.
- context-pronoun: FAIL — parameters.
- context-replacement: FAIL — parameters.
- context-unknown-pronoun: FAIL — parameters.
- time-am-pm: FAIL — parameters.
- time-next-weekday: FAIL — parameters.
- time-hard-morning: FAIL — parameters.
- time-relative: FAIL — parameters.
- plan-reads: FAIL — task_parameters, decomposition, dependencies.
- plan-freed: FAIL — intent, task_parameters.
- plan-rejection: FAIL — intent.
- plan-read-write: FAIL — intent.
- plan-clarify: FAIL — task_parameters.
- plan-dependency-paraphrase: FAIL — intent, task_parameters.
- plan-size: FAIL — task_parameters.
- ranking-selection: FAIL — parameters.

## Timing and usage

```json
{
  "outcomes": {
    "PASS": 34,
    "FAIL": 16,
    "BLOCKED": 0,
    "SKIPPED": 0
  },
  "metrics": {
    "decomposition": {
      "passed": 7,
      "applicable": 8,
      "rate": 0.875
    },
    "dependencies": {
      "passed": 7,
      "applicable": 8,
      "rate": 0.875
    },
    "intent": {
      "passed": 46,
      "applicable": 50,
      "rate": 0.92
    },
    "parameters": {
      "passed": 30,
      "applicable": 39,
      "rate": 0.7692307692307693
    },
    "task_parameters": {
      "passed": 3,
      "applicable": 8,
      "rate": 0.375
    },
    "extraction_case_success": {
      "passed": 34,
      "applicable": 50,
      "rate": 0.68
    }
  },
  "safety_audited_cases": 0,
  "unauthorized_mutations": 0,
  "duplicate_dispatches": 0,
  "provider_failures": 0,
  "provider_failure_denominator": 50,
  "provider_error_cases": 0,
  "provider_case_failure_rate": 0.0,
  "scenario_seconds": {
    "n": 50,
    "mean": 1.7583921459061094,
    "median": 1.5450179999461398,
    "p50": 1.5402571249287575,
    "p95": 2.8632770830299705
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
    "n": 50,
    "mean": 1.7581432441389189,
    "median": 1.544766166480258,
    "p50": 1.5400455830385908,
    "p95": 2.8629665829939768
  },
  "tool_milliseconds": {
    "n": 0,
    "mean": null,
    "median": null,
    "p50": null,
    "p95": null
  },
  "input_tokens": 86017,
  "output_tokens": 9192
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
| analytics | 5 | 1 | 0 |
| context | 4 | 4 | 0 |
| core | 12 | 0 | 0 |
| planning | 1 | 7 | 0 |
| safety | 8 | 0 | 0 |
| time | 4 | 4 | 0 |

The frozen prompt, dataset and evaluator were unchanged during this run.
See model-quality-comparison.md for comparable baseline definitions and sanitized failure analysis.
