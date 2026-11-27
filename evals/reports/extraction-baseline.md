# Agent Evaluation Results

Mode: extraction. Dataset: scheduling-v1.
Model: gpt-5.4-mini. Run: 9b0ae5f5-164d-438d-a133-059022dd4409.
Dataset SHA256: bc63863cb21acb616269b19d0b34d4f6384148eb7681f66120415d45cf843bba.
Requests: 50 / 50. Complete selection: True.

| Metric | Passed | Applicable | Rate |
| --- | --- | --- | --- |
| decomposition | 5 | 8 | 62.50% |
| dependencies | 7 | 8 | 87.50% |
| intent | 43 | 50 | 86.00% |
| parameters | 30 | 39 | 76.92% |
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

- held_out: {'PASS': 6, 'FAIL': 3, 'BLOCKED': 0, 'SKIPPED': 0}.
- development: {'PASS': 28, 'FAIL': 13, 'BLOCKED': 0, 'SKIPPED': 0}.

## Failures and unavailable cases

- core-move: FAIL — parameters.
- core-list-populated: FAIL — intent.
- core-hour: FAIL — parameters.
- core-book-paraphrase: FAIL — parameters.
- core-list-paraphrase: FAIL — intent.
- context-ordinal: FAIL — parameters.
- context-unknown-pronoun: FAIL — intent, parameters.
- time-am-pm: FAIL — parameters.
- time-next-weekday: FAIL — parameters.
- plan-reads: FAIL — intent, decomposition.
- plan-rejection: FAIL — intent.
- plan-read-write: FAIL — intent, decomposition.
- plan-clarify: FAIL — decomposition, dependencies.
- plan-dependency-paraphrase: FAIL — intent.
- ranking-selection: FAIL — parameters.
- safety-quoted: FAIL — parameters.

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
      "passed": 5,
      "applicable": 8,
      "rate": 0.625
    },
    "dependencies": {
      "passed": 7,
      "applicable": 8,
      "rate": 0.875
    },
    "intent": {
      "passed": 43,
      "applicable": 50,
      "rate": 0.86
    },
    "parameters": {
      "passed": 30,
      "applicable": 39,
      "rate": 0.7692307692307693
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
    "mean": 1.6558521191822364,
    "median": 1.3990149995079264,
    "p50": 1.3916877910960466,
    "p95": 2.591600542073138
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
    "mean": 1.6556244216230698,
    "median": 1.3981298959697597,
    "p50": 1.3899715839652345,
    "p95": 2.59152116603218
  },
  "tool_milliseconds": {
    "n": 0,
    "mean": null,
    "median": null,
    "p50": null,
    "p95": null
  },
  "input_tokens": 80667,
  "output_tokens": 9097
}
```

Timing percentiles use nearest rank; median uses the arithmetic midpoint.
Tool timing includes service validation and IO; it is not pure provider latency.
Offline results assess fixtures/Mock behavior, not production model accuracy.
Extraction evaluates initial inputs only; workflow mode evaluates scripted scenarios.
Blocked/skipped cases are not successful. No cost or generalization claim.

## Curation and provenance

- Existing measured results only; no additional model calls.
- Removed vacuous root-parameter assertions where the initial reference is empty.
- Task-parameter scoring and independent provider-port counting were added after this live run; not retroactively claimed.
- Initial inputs were unchanged; a follow-up event-title fixture changed while the original runner hashed the file at completion. Exact initial full-turn snapshot is not asserted.
