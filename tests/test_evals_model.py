"""TASK-8 B1: Eval/Task/Criterion models with 6.1 validation rules."""

import json

import pytest

from helpers_evals import make_eval_dir
from mloop.errors import MLoopError
from mloop.evals.model import (
    Criterion,
    Eval,
    EvalValidationError,
    TrialOutcome,
    TrialRecord,
    load_eval,
    load_task,
    load_tasks,
)


def test_b1_valid_declaration_roundtrip(tmp_path) -> None:
    eval_root = make_eval_dir(tmp_path)
    eval_obj = load_eval(eval_root)
    assert eval_obj.eval_id == "demo-fix"
    assert eval_obj.task_count == 5
    assert eval_obj.signal_type == "tests"
    assert eval_obj.validity == "draft"
    eval_obj.save(eval_root)
    assert load_eval(eval_root) == eval_obj


def test_b1_slug_regex_enforced() -> None:
    with pytest.raises(EvalValidationError, match="eval_id"):
        Eval(eval_id="Bad_Id", signal_type="tests", task_count=5)
    with pytest.raises(EvalValidationError, match="eval_id"):
        Eval(eval_id="ab", signal_type="tests", task_count=5)  # too short
    with pytest.raises(EvalValidationError, match="eval_id"):
        Eval(eval_id="x" * 41, signal_type="tests", task_count=5)  # too long


def test_b1_task_count_minimum_five() -> None:
    with pytest.raises(EvalValidationError, match="task_count"):
        Eval(eval_id="tiny-eval", signal_type="tests", task_count=4)


def test_b1_signal_type_enum() -> None:
    with pytest.raises(EvalValidationError, match="signal_type"):
        Eval(eval_id="sig-eval", signal_type="mood", task_count=5)
    for signal in ("tests", "metric", "scalar", "rubric", "claims"):
        assert Eval(eval_id="sig-eval", signal_type=signal, task_count=5) is not None


def test_b1_criterion_bounds_and_placeholders() -> None:
    with pytest.raises(EvalValidationError, match="workspace"):
        Criterion(command="python judge.py")
    assert Criterion().command  # defaults are a valid declaration
    with pytest.raises(EvalValidationError, match="bounds"):
        Criterion(min_score=1.0, pass_score=1.0)
    with pytest.raises(EvalValidationError, match="timeout"):
        Criterion(timeout_seconds=0)


def test_b1_load_tasks_and_single_task(tmp_path) -> None:
    eval_root = make_eval_dir(tmp_path)
    tasks = load_tasks(eval_root)
    assert [t.task_id for t in tasks] == [f"task-00{i}" for i in range(1, 6)]
    assert tasks[0].function == "add"
    assert tasks[0].cases[0] == {"args": [2, 3], "expected": 5}
    single = load_task(eval_root / "tasks" / "task-001.json")
    assert single.task_id == "task-001"


def test_b1_load_eval_missing_declaration(tmp_path) -> None:
    with pytest.raises(EvalValidationError, match="missing"):
        load_eval(tmp_path / "nowhere")


def test_b1_trial_record_outcome_discipline() -> None:
    with pytest.raises(EvalValidationError, match="outcome"):
        TrialRecord(trial_id="t", eval_id="e", variant="v", task_id="k", rep=0, outcome="superb")
    with pytest.raises(EvalValidationError, match="requires a score"):
        TrialRecord(trial_id="t", eval_id="e", variant="v", task_id="k", rep=0, outcome=TrialOutcome.SCORED)
    record = TrialRecord(
        trial_id="t", eval_id="e", variant="v", task_id="k", rep=0, outcome=TrialOutcome.SCORED, score=0.5
    )
    assert record.outcome == TrialOutcome.SCORED
    assert set(TrialOutcome.ALL) == {
        "scored",
        "judge_pending",
        "evaluator_error",
        "runtime_failure",
        "unscored",
    }
    assert issubclass(EvalValidationError, MLoopError)


# --- R-A finding 4 (M2 first fix): task_id is slug-validated at load time so
# an adopted third-party task file cannot drive judge argv or evidence paths
# out of .mloop by traversal.
def test_task_id_traversal_refused(tmp_path) -> None:
    eval_root = make_eval_dir(tmp_path)
    evil = eval_root / "tasks" / "task-099.json"
    evil.write_text(
        json.dumps({"task_id": "../../evals/demo-fix/eval", "title": "x", "cases": []}),
        encoding="utf-8",
    )
    with pytest.raises(EvalValidationError, match=r"task_id .* must match"):
        load_task(evil)


def test_task_id_absolute_and_special_chars_refused(tmp_path) -> None:
    eval_root = make_eval_dir(tmp_path)
    for bad in ("C:\\Users\\evil", "task with space", "ab", "a" * 41):
        task_file = eval_root / "tasks" / "task-098.json"
        task_file.write_text(
            json.dumps({"task_id": bad, "title": "x", "cases": []}), encoding="utf-8"
        )
        with pytest.raises(EvalValidationError, match=r"task_id .* must match"):
            load_task(task_file)


def test_task_id_slug_fallback_stem_accepted(tmp_path) -> None:
    eval_root = make_eval_dir(tmp_path)
    task_file = eval_root / "tasks" / "task-097.json"
    task_file.write_text(json.dumps({"title": "stem fallback", "cases": []}), encoding="utf-8")
    assert load_task(task_file).task_id == "task-097"
