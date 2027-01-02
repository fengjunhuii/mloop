"""AC-M5-2: judge sandbox feasible subset (TASK-2) — environment purification
plus per-task workspace snapshot. Network isolation is stdlib-infeasible and
is declared as a known boundary in docs/judge-adopt-policy.md (not testable
here). Score JSON contract (B3) and timeout behavior must not regress.
"""

import json
import tempfile
from pathlib import Path

from helpers_evals import GOOD_SOLUTION, make_eval_dir, make_workspace
from mloop.evals.model import TrialOutcome, load_eval, load_tasks
from mloop.evals.runner import EvalRunner, judge_sandbox_env


def _runner(tmp_path, *, judge=None, solution=GOOD_SOLUTION, **kwargs):
    if judge is not None:
        kwargs["judge"] = judge
    eval_root = make_eval_dir(tmp_path, **kwargs)
    eval_obj = load_eval(eval_root)
    tasks = load_tasks(eval_root)
    runner = EvalRunner(eval_obj, eval_root, workspace=make_workspace(tmp_path, solution))
    return runner, tasks


def test_env_strips_sensitive_and_mloop_keys() -> None:
    base = {
        "PATH": r"C:\Windows", "SYSTEMROOT": r"C:\Windows", "TEMP": r"C:\Temp",
        "API_KEY": "sk-secret", "OPENAI_TOKEN": "tok", "MY_SECRET": "s",
        "DB_CREDENTIALS": "creds", "AWS_ACCESS_KEY_ID": "k", "GITHUB_PAT": "p",
        "MLOOP_LIVE_MODEL": "1", "MLOOP_CONFIG": "x", "SOME_SESSION_COOKIE": "c",
    }
    env = judge_sandbox_env(base)
    assert env["PATH"] == r"C:\Windows"
    assert env["SYSTEMROOT"] == r"C:\Windows"
    for key in ("API_KEY", "OPENAI_TOKEN", "MY_SECRET", "DB_CREDENTIALS",
                "AWS_ACCESS_KEY_ID", "GITHUB_PAT", "MLOOP_LIVE_MODEL",
                "MLOOP_CONFIG", "SOME_SESSION_COOKIE"):
        assert key not in env
    assert env["PYTHONDONTWRITEBYTECODE"] == "1"


def test_env_keeps_processor_prefix_and_empty_base_still_boots() -> None:
    env = judge_sandbox_env({"PROCESSOR_ARCHITECTURE": "AMD64"})
    assert env["PROCESSOR_ARCHITECTURE"] == "AMD64"
    assert judge_sandbox_env({})["PYTHONDONTWRITEBYTECODE"] == "1"


def test_env_from_real_environ_exposes_no_secret_or_mloop_key() -> None:
    env = judge_sandbox_env()
    for key in env:
        upper = key.upper()
        assert "KEY" not in upper and "TOKEN" not in upper and "SECRET" not in upper
        assert "CREDENTIAL" not in upper
        assert not upper.startswith("MLOOP_")


WRITING_JUDGE = """\
import json, sys
from pathlib import Path
argv = sys.argv[1:]
ws = Path(argv[argv.index('--workspace') + 1])
(ws / 'judge_junk.txt').write_text('judge was here', encoding='utf-8')
print(json.dumps({'score': 1.0, 'wrote_to': str(ws)}))
"""


def test_judge_writes_land_in_snapshot_not_original_workspace(tmp_path) -> None:
    runner, tasks = _runner(tmp_path, judge=WRITING_JUDGE)
    workspace = runner._workspace
    original = (workspace / "calculator.py").read_text(encoding="utf-8")
    result = runner.run_tasks(tasks, variant="candidate")
    assert all(r.outcome == TrialOutcome.SCORED and r.score == 1.0 for r in result.results)
    # the junk write went to the snapshot copy, never to the original workspace
    wrote_to = json.loads(result.results[0].stdout)["wrote_to"]
    assert not wrote_to.startswith(str(workspace))
    assert not (workspace / "judge_junk.txt").exists()
    assert (workspace / "calculator.py").read_text(encoding="utf-8") == original


def test_snapshot_temp_dir_cleaned_after_run(tmp_path, monkeypatch) -> None:
    runner, tasks = _runner(tmp_path)
    created: list[str] = []
    real_mkdtemp = tempfile.mkdtemp

    def spy(prefix: str = "") -> str:
        path = real_mkdtemp(prefix=prefix)
        if prefix == "mloop-judge-snap-":
            created.append(path)
        return path

    monkeypatch.setattr(tempfile, "mkdtemp", spy)
    result = runner.run_tasks(tasks, variant="candidate")
    assert all(r.outcome == TrialOutcome.SCORED for r in result.results)
    assert created, "runner must create its snapshot via tempfile.mkdtemp"
    for path in created:
        assert not Path(path).exists(), f"snapshot not cleaned: {path}"


def test_timeout_outcome_unchanged_under_sandbox(tmp_path) -> None:
    slow_judge = "import json, time\ntime.sleep(3)\nprint(json.dumps({'score': 1.0}))\n"
    runner, tasks = _runner(tmp_path, judge=slow_judge)
    runner._timeout = 1
    result = runner.run_tasks(tasks, variant="candidate")
    assert all(r.outcome == TrialOutcome.RUNTIME_FAILURE for r in result.results)
    assert "timed out" in result.results[0].detail


def test_scoring_contract_intact_under_sandbox(tmp_path) -> None:
    runner, tasks = _runner(tmp_path)
    result = runner.run_tasks(tasks, variant="candidate")
    assert all(r.outcome == TrialOutcome.SCORED and r.score == 1.0 for r in result.results)
    assert len(result.run_digest) == 64
    assert result.aggregate_score(runner._eval.criterion) == 1.0


def test_snapshot_copytree_failure_maps_to_evaluator_error(tmp_path, monkeypatch) -> None:
    # an AV-locked workspace file must degrade to one task's evaluator_error,
    # never an unhandled OSError above run() (review F-1, 2027-01-02)
    runner, tasks = _runner(tmp_path)
    workspace = runner._workspace
    original = (workspace / "calculator.py").read_text(encoding="utf-8")

    def locked_copytree(*args, **kwargs):
        raise PermissionError(32, "The process cannot access the file")

    monkeypatch.setattr("mloop.evals.runner.shutil.copytree", locked_copytree)
    result = runner.run_tasks(tasks, variant="candidate")
    assert all(r.outcome == TrialOutcome.EVALUATOR_ERROR for r in result.results)
    assert "snapshot failed" in result.results[0].detail
    assert (workspace / "calculator.py").read_text(encoding="utf-8") == original


def test_snapshot_cleanup_exhaustion_warns_on_stderr(tmp_path, monkeypatch, capsys) -> None:
    # exhausted bounded retries leave the temp dir behind WITH a stderr trace,
    # and never crash a run whose scores are already computed (review F-2)
    runner, tasks = _runner(tmp_path)

    def locked_rmtree(path):
        raise PermissionError(32, "delete-pending")

    monkeypatch.setattr("mloop.evals.runner.shutil.rmtree", locked_rmtree)
    result = runner.run_tasks(tasks, variant="candidate")
    assert all(r.outcome == TrialOutcome.SCORED for r in result.results)
    captured = capsys.readouterr()
    assert "mloop-judge-snap-" in captured.err
