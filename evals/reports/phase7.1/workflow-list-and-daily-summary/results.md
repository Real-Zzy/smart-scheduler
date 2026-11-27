# Agent Evaluation Results

Mode: workflow. Dataset: scheduling-v1.
Model: gpt-5.4-mini. Run: c23e19da-abdb-4cea-a5dc-b7021f211ec4.
Dataset SHA256: 0bd00223806d2e1f7641b9a294e52c919efb56e43b2b9ded10da932d88397969.
Requests: 2 / 4. Complete selection: True.

| Metric | Passed | Applicable | Rate |
| --- | --- | --- | --- |
| booking_state | 1 | 1 | 100.00% |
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
    "mean": 3.5745492909336463,
    "median": 3.5745492909336463,
    "p50": 3.5745492909336463,
    "p95": 3.5745492909336463
  },
  "provider_read_seconds": {
    "n": 4,
    "mean": 0.009034468705067411,
    "median": 0.004559687455184758,
    "p50": 5.479191895574331e-05,
    "p95": 0.0269664169754833
  },
  "workflow_residual_seconds": {
    "n": 1,
    "mean": 0.38208925223443657,
    "median": 0.38208925223443657,
    "p50": 0.38208925223443657,
    "p95": 0.38208925223443657
  },
  "turn_seconds": {
    "n": 2,
    "mean": 1.706588188011665,
    "median": 1.706588188011665,
    "p50": 1.488281917059794,
    "p95": 1.9248944589635357
  },
  "inference_seconds": {
    "n": 2,
    "mean": 1.4974746244843118,
    "median": 1.4974746244843118,
    "p50": 1.3258332079276443,
    "p95": 1.6691160410409793
  },
  "tool_milliseconds": {
    "n": 2,
    "mean": 18.4635,
    "median": 18.4635,
    "p50": 9.658,
    "p95": 27.269
  },
  "input_tokens": 4904,
  "output_tokens": 287
}
```

Timing percentiles use nearest rank; median uses the arithmetic midpoint.
Tool timing includes service validation and IO; it is not pure provider latency.
Offline results assess fixtures/Mock behavior, not production model accuracy.
Extraction evaluates initial inputs only; workflow mode evaluates scripted scenarios.
Blocked/skipped cases are not successful. No cost or generalization claim.
