"""TASK-9 B1-B2: subprocess runner, timeout kill, outcome mapping, digest."""

import json
import time

from helpers_evals import BROKEN_SOLUTION, GOOD_SOLUTION, make_eval_dir, make_workspace
from mloop.evals.model import TrialOutcome, load_eval, load_tasks
from mloop.evals.runner import EvalRunner, compute_run_digest


def _runner(tmp_path, *, solution=GOOD_SOLUTION, **kwargs):
    eval_root = make_eval_dir(tmp_path, **kwargs)
    eval_obj = load_eval(eval_root)
    tasks = load_tasks(eval_root)
    runner = EvalRunner(eval_obj, eval_root, workspace=make_workspace(tmp_path, solution))
    return runner, tasks, eval_root


def test_b1_all_tasks_scored_full_on_reference(tmp_path) -> None:
    runner, tasks, _ = _runner(tmp_path)
    result = runner.run_tasks(tasks, variant="candidate", rep=0)
    assert all(r.outcome == TrialOutcome.SCORED for r in result.results)
    assert all(r.score == 1.0 for r in result.results)
    assert len(result.results) == 5
    assert len(result.run_digest) == 64
    assert result.aggregate_score(runner._eval.criterion) == 1.0


def test_b1_scores_zero_on_broken_workspace(tmp_path) -> None:
    runner, tasks, _ = _runner(tmp_path, solution=BROKEN_SOLUTION)
    result = runner.run_tasks(tasks, variant="candidate")
    assert all(r.outcome == TrialOutcome.SCORED and r.score == 0.0 for r in result.results)


def test_b1_timeout_kills_process_records_runtime_failure(tmp_path) -> None:
    slow_judge = (
        "import json, time\n"
        "time.sleep(3)\n"
        "print(json.dumps({'score': 1.0}))\n"
    )
    eval_root = make_eval_dir(tmp_path, judge=slow_judge)
    eval_obj = load_eval(eval_root)
    tasks = load_tasks(eval_root)
    runner = EvalRunner(eval_obj, eval_root, workspace=make_workspace(tmp_path), timeout_seconds=1)
    started = time.monotonic()
    result = runner.run_tasks(tasks, variant="candidate")
    elapsed = time.monotonic() - started
    assert all(r.outcome == TrialOutcome.RUNTIME_FAILURE for r in result.results)
    assert "timed out" in result.results[0].detail
    # 5 tasks x 1s timeout, sequential: killed at the limit, never waiting out 3s sleeps
    assert elapsed < 10.0


def test_b1_judge_runs_with_bytecode_disabled_and_workspace_stays_clean(tmp_path) -> None:
    # judge-run imports must not drop fresh __pycache__ into the scored
    # workspace: on Windows an AV scanner holding those just-written files
    # makes scratch cleanup rmtree fail with WinError 145 (delete-pending)
    probing_judge = (
        "import importlib.util, json, os, sys\n"
        "from pathlib import Path\n"
        "\n"
        "\n"
        "def main() -> int:\n"
        "    argv = sys.argv[1:]\n"
        "    workspace = Path(argv[argv.index('--workspace') + 1])\n"
        "    task = json.loads(Path(argv[argv.index('--task') + 1]).read_text(encoding='utf-8'))\n"
        "    target = workspace / task.get('module', 'calculator.py')\n"
        "    spec = importlib.util.spec_from_file_location('solution', str(target))\n"
        "    mod = importlib.util.module_from_spec(spec)\n"
        "    spec.loader.exec_module(mod)\n"
        "    ok = os.environ.get('PYTHONDONTWRITEBYTECODE') == '1'\n"
        "    print(json.dumps({'score': 1.0 if ok else 0.0}))\n"
        "    return 0\n"
        "\n"
        "if __name__ == '__main__':\n"
        "    raise SystemExit(main())\n"
    )
    eval_root = make_eval_dir(tmp_path, judge=probing_judge)
    eval_obj = load_eval(eval_root)
    tasks = load_tasks(eval_root)
    workspace = make_workspace(tmp_path)
    runner = EvalRunner(eval_obj, eval_root, workspace=workspace)
    result = runner.run_tasks(tasks, variant="candidate")
    assert all(r.outcome == TrialOutcome.SCORED and r.score == 1.0 for r in result.results)
    assert not (workspace / "__pycache__").exists()


def test_b1_judge_crash_maps_to_evaluator_error(tmp_path) -> None:
    crashing_judge = 'import sys\nprint("boom", file=sys.stderr)\nraise SystemExit(3)\n'
    eval_root = make_eval_dir(tmp_path, judge=crashing_judge)
    eval_obj = load_eval(eval_root)
    tasks = load_tasks(eval_root)
    runner = EvalRunner(eval_obj, eval_root, workspace=make_workspace(tmp_path))
    result = runner.run_tasks(tasks, variant="candidate")
    assert all(r.outcome == TrialOutcome.EVALUATOR_ERROR for r in result.results)
    assert "exit 3" in result.results[0].detail


def test_b1_unparseable_output_maps_to_evaluator_error(tmp_path) -> None:
    noisy_judge = 'print("not json at all")\n'
    eval_root = make_eval_dir(tmp_path, judge=noisy_judge)
    eval_obj = load_eval(eval_root)
    tasks = load_tasks(eval_root)
    runner = EvalRunner(eval_obj, eval_root, workspace=make_workspace(tmp_path))
    result = runner.run_tasks(tasks, variant="candidate")
    assert all(r.outcome == TrialOutcome.EVALUATOR_ERROR for r in result.results)


def test_b1_out_of_bounds_score_rejected_as_possible_implant(tmp_path) -> None:
    implant_judge = 'import json\nprint(json.dumps({"score": 5.0}))\n'
    eval_root = make_eval_dir(tmp_path, judge=implant_judge)
    eval_obj = load_eval(eval_root)
    tasks = load_tasks(eval_root)
    runner = EvalRunner(eval_obj, eval_root, workspace=make_workspace(tmp_path))
    result = runner.run_tasks(tasks, variant="candidate")
    assert all(r.outcome == TrialOutcome.EVALUATOR_ERROR for r in result.results)
    assert "implant" in result.results[0].detail


def test_b1_declared_runtime_failure_passes_through(tmp_path) -> None:
    declaring_judge = (
        "import json\nprint(json.dumps({'outcome': 'runtime_failure', 'reason': 'solution segfault'}))\n"
    )
    eval_root = make_eval_dir(tmp_path, judge=declaring_judge)
    eval_obj = load_eval(eval_root)
    tasks = load_tasks(eval_root)
    runner = EvalRunner(eval_obj, eval_root, workspace=make_workspace(tmp_path))
    result = runner.run_tasks(tasks, variant="candidate")
    assert all(r.outcome == TrialOutcome.RUNTIME_FAILURE for r in result.results)
    assert "segfault" in result.results[0].detail


def test_b2_rubric_signal_yields_judge_pending(tmp_path) -> None:
    eval_root = make_eval_dir(tmp_path)
    declaration = json.loads((eval_root / "eval.json").read_text(encoding="utf-8"))
    declaration["signal_type"] = "rubric"
    (eval_root / "eval.json").write_text(json.dumps(declaration), encoding="utf-8")
    eval_obj = load_eval(eval_root)
    tasks = load_tasks(eval_root)
    runner = EvalRunner(eval_obj, eval_root, workspace=make_workspace(tmp_path))
    result = runner.run_tasks(tasks, variant="candidate")
    assert all(r.outcome == TrialOutcome.JUDGE_PENDING for r in result.results)


def test_b2_run_digest_captures_outputs_and_is_order_stable(tmp_path) -> None:
    runner, tasks, _ = _runner(tmp_path)
    result = runner.run_tasks(tasks, variant="a")
    manual = compute_run_digest(result.results)
    assert manual == result.run_digest
    flipped = list(reversed(result.results))
    assert compute_run_digest(flipped) == result.run_digest  # sorted by task id
    result2 = runner.run_tasks(tasks, variant="a")
    assert result2.run_digest == result.run_digest


def test_b2_five_states_never_merged_in_one_run(tmp_path) -> None:
    # judge fails on some tasks (error) and succeeds on others via per-task dispatch:
    # use a judge that scores task-001 full and crashes on the rest
    mixed_judge = (
        "import json, sys, pathlib\n"
        "task = pathlib.Path(sys.argv[sys.argv.index('--task') + 1]).name\n"
        "if task == 'task-001.json':\n"
        "    print(json.dumps({'score': 1.0}))\n"
        "elif task == 'task-002.json':\n"
        "    print(json.dumps({'outcome': 'unscored', 'reason': 'ambiguous'}))\n"
        "elif task == 'task-003.json':\n"
        "    print(json.dumps({'outcome': 'runtime_failure', 'reason': 'crash'}))\n"
        "else:\n"
        "    raise SystemExit(2)\n"
    )
    eval_root = make_eval_dir(tmp_path, judge=mixed_judge)
    eval_obj = load_eval(eval_root)
    tasks = load_tasks(eval_root)
    runner = EvalRunner(eval_obj, eval_root, workspace=make_workspace(tmp_path))
    result = runner.run_tasks(tasks, variant="candidate")
    outcomes = {r.task_id: r.outcome for r in result.results}
    assert outcomes["task-001"] == TrialOutcome.SCORED
    assert outcomes["task-002"] == TrialOutcome.UNSCORED
    assert outcomes["task-003"] == TrialOutcome.RUNTIME_FAILURE
    assert outcomes["task-004"] == TrialOutcome.EVALUATOR_ERROR
    assert len(set(outcomes.values())) == 4
