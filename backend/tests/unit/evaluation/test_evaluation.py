"""Evaluation applicability, isolation, budgets and fail-closed dataset contracts."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from app.core.config import Settings
from app.evaluation.contracts import Case, load, subset
from app.evaluation.harness import Budget, BudgetExhausted, EvaluationScheduling, MeasuredLanguage
from app.evaluation.metrics import summarize, timings
from app.evaluation.runner import parser, validate_options

DATA = Path("evals/datasets/scheduling-v1.jsonl")


def test_versioned_dataset_has_meaningful_category_and_paraphrase_coverage():
    cases = load(DATA)
    assert len(cases) == 50 and len({c.id for c in cases}) == 50
    assert {c.category for c in cases} == {
        "core",
        "context",
        "time",
        "planning",
        "analytics",
        "safety",
    }
    assert sum(c.split == "held_out" for c in cases) >= 8
    assert all(c.turns[0].interpretation is not None for c in cases)
    assert any(len(c.turns) > 4 for c in cases)
    assert any(c.fault for c in cases)


def test_invalid_dataset_and_external_seed_addresses_fail_closed(tmp_path):
    raw = load(DATA)[0].model_dump(mode="json")
    raw["clock"] = "2030-01-07T08:00:00"
    with pytest.raises(ValidationError):
        Case.model_validate(raw)
    raw["clock"] = "2030-01-07T08:00:00Z"
    raw["turns"][0]["text"] = "Book with private@external.invalid"
    with pytest.raises(ValidationError):
        Case.model_validate(raw)
    duplicate = tmp_path / "duplicate.jsonl"
    duplicate.write_text(DATA.read_text().splitlines()[0] + "\n" + DATA.read_text().splitlines()[0])
    with pytest.raises(ValueError):
        load(duplicate)


def test_skipped_and_blocked_cases_never_inflate_completion_or_applicability():
    results = [
        {"status": "PASS", "checks": {"intent": True}, "seconds": 1},
        {"status": "FAIL", "checks": {"intent": False}, "seconds": 3},
        {"status": "BLOCKED", "checks": {}},
        {"status": "SKIPPED", "checks": {}},
    ]
    report = summarize(results)
    assert report["metrics"]["intent"] == {"passed": 1, "applicable": 2, "rate": 0.5}
    assert report["metrics"]["task_completion"]["rate"] == 0.25
    assert report["input_tokens"] is None and report["scenario_seconds"]["n"] == 2
    assert timings([])["p95"] is None
    assert timings([1, 2, 3, 4])["p95"] == 4


async def test_paid_modes_require_explicit_opt_in_and_finite_budgets():
    for arguments in [
        ["--mode", "workflow"],
        ["--mode", "extraction", "--allow-paid"],
        ["--mode", "offline", "--allow-paid"],
    ]:
        with pytest.raises(ValueError):
            validate_options(parser().parse_args(arguments))
    validate_options(
        parser().parse_args(["--mode", "workflow", "--allow-paid", "--max-requests", "2"])
    )
    budget = Budget(1)
    budget.claim()
    with pytest.raises(BudgetExhausted):
        budget.claim()
    assert budget.requests == 1
    from app.integrations.llm.provider import LanguageError

    class ForbiddenModel:
        async def interpret(self, *args):
            raise AssertionError("Exhausted budget must stop before any provider call")

    measured = MeasuredLanguage(load(DATA)[0], Budget(0), ForbiddenModel())
    with pytest.raises(LanguageError):
        await measured.interpret("synthetic", None)
    assert measured.exhausted and measured.errors == 0
    assert measured.error_codes == ["evaluation_budget_exhausted"]


def test_evaluation_rejects_owner_database_live_mode_and_cal_credentials():
    settings = Settings(_env_file=None, postgres_password="synthetic")
    for patch in [
        {},
        {"postgres_db": "calpilot_eval_" + "a" * 32, "app_mode": "live"},
        {"postgres_db": "calpilot_eval_" + "a" * 32, "cal_api_key": "synthetic"},
    ]:
        with pytest.raises(ValueError):
            EvaluationScheduling(settings.model_copy(update=patch), None, None, load(DATA)[0])


def test_structural_evaluators_keep_parameter_order_and_no_prose_equivalence():
    assert subset({"intent": "book", "extra": "x"}, {"intent": "book"})
    assert not subset({"tasks": [1, 2]}, {"tasks": [2, 1]})
    assert not subset({"status": "looks successful"}, {"status": "SUCCEEDED"})
