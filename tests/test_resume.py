"""TASK-9 (AC-M2-4): force-kill mid-run, then --resume continues from the
settlement breakpoint with no double-billing. Windows leg runs taskkill /F;
the POSIX kill -9 leg activates on non-Windows platforms (CI leg pending row-1
billing fix)."""

import json
import os
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "fixtures"))
sys.path.insert(0, str(Path(__file__).parent))

from fake_provider import FakeModelClient, text_response

from helpers_evals import make_eval_dir
from mloop import cli
from mloop.storage import Store

SRC = Path(__file__).parent.parent / "src"


def _run_in(cwd: Path, argv: list[str], expect: int | None = None):
    previous = os.getcwd()
    os.chdir(cwd)
    try:
        code = cli.main(argv)
    finally:
        os.chdir(previous)
    if expect is not None:
        assert code == expect
    return code


def _prepare(tmp_path: Path, budget_rounds: int = 2) -> tuple[Path, str]:
    workspace = tmp_path / "repo"
    workspace.mkdir()
    (workspace / "calculator.py").write_text("def add(a, b):\n    raise NotImplementedError\n", encoding="utf-8")
    source = make_eval_dir(tmp_path / "evalsrc")
    _run_in(workspace, ["init"], 0)
    _run_in(workspace, ["eval", "new", "demo-fix", "--tasks-dir", str(source)], 0)
    _run_in(workspace, ["eval", "check", "demo-fix"], 0)
    _run_in(workspace, ["eval", "freeze", "demo-fix", "--yes"], 0)
    _run_in(workspace, ["goal", "new", "--title", "resume", "--eval", "demo-fix",
                        "--budget-rounds", str(budget_rounds)], 0)
    import contextlib
    import io

    previous = os.getcwd()
    os.chdir(workspace)
    buffer = io.StringIO()
    try:
        with contextlib.redirect_stdout(buffer):
            cli.main(["--json", "goal", "list"])
    finally:
        os.chdir(previous)
    goal_id = json.loads(buffer.getvalue())["goals"][0]["goal_id"]
    return workspace, goal_id


def _ledger(workspace: Path, goal_id: str) -> list[dict]:
    store = Store(workspace / ".mloop" / "mloop.db")
    try:
        return store.read_ledger(workspace / ".mloop", goal_id)
    finally:
        store.close()


def _kill(process: subprocess.Popen) -> None:
    if os.name == "nt":
        subprocess.run(["taskkill", "/F", "/PID", str(process.pid)], check=False, capture_output=True)
    else:
        process.kill()  # SIGKILL
    process.wait(timeout=30)


def test_b4_kill_then_resume_single_billing(tmp_path: Path, monkeypatch) -> None:
    workspace, goal_id = _prepare(tmp_path)
    fixtures_dir = str(Path(__file__).parent / "fixtures")
    driver = tmp_path / "run_driver.py"
    driver.write_text(
        "import sys\n"
        f"sys.path.insert(0, r'{SRC}')\n"
        f"sys.path.insert(0, r'{fixtures_dir}')\n"
        "from fake_provider import FakeModelClient, text_response\n"
        "from mloop import cli\n"
        "cli._build_model_client = lambda: FakeModelClient(\n"
        "    responses=[text_response('working') for _ in range(40)])\n"
        "raise SystemExit(cli.main(['run', '--goal', sys.argv[1], '--variant', 'candidate']))\n",
        encoding="utf-8",
    )
    env = dict(os.environ)
    env["PYTHONPATH"] = str(SRC)
    process = subprocess.Popen(
        [sys.executable, str(driver), goal_id],
        cwd=workspace,
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    deadline = time.time() + 120
    while time.time() < deadline:
        if len(_ledger(workspace, goal_id)) >= 1:
            break
        if process.poll() is not None:
            raise AssertionError("run process died before producing a ledger row")
        time.sleep(0.3)
    _kill(process)

    # resume in-process from the settlement breakpoint
    responses = [text_response("continue") for _ in range(40)]
    monkeypatch.setattr(cli, "_build_model_client", lambda: FakeModelClient(responses=list(responses)))
    import contextlib
    import io

    previous = os.getcwd()
    os.chdir(workspace)
    buffer = io.StringIO()
    try:
        with contextlib.redirect_stdout(buffer):
            exit_code = cli.main(["--json", "run", "--goal", goal_id, "--variant", "candidate",
                                  "--resume", "--patience", "99"])
    finally:
        os.chdir(previous)
    assert exit_code == 0
    payload = json.loads(buffer.getvalue())
    assert payload["outcome"] == "budget_exhausted"

    ledger = _ledger(workspace, goal_id)
    iters = [row["iter"] for row in ledger]
    assert iters == sorted(iters) and len(iters) == len(set(iters)), f"ledger iters not monotonic: {iters}"

    store = Store(workspace / ".mloop" / "mloop.db")
    try:
        trials = store.list_trials(eval_id="demo-fix", variant="candidate")
        cells = [(t.task_id, t.rep) for t in trials]
        assert len(cells) == len(set(cells)), "duplicate (task, rep) cell = double billing"
        # settlement replay of an existing id must not create a row
        replay = trials[0]
        created_id, created = store.record_trial_settlement(replay)
        assert created is False and created_id == replay.trial_id
        goal = store.get_goal(goal_id)
        assert goal is not None and goal["status"] == "done"
    finally:
        store.close()

    audit = (workspace / ".mloop" / "audit.jsonl").read_text(encoding="utf-8")
    assert "lease_force_resume" in audit  # X7 takeover left a trail


# ---------------------------------------------------------------- F-01: kill-window orphan trials


def _plant_partial_iteration(workspace: Path, goal_id: str, eval_id: str, variant: str) -> None:
    """Recreate the F-01 kill window by hand: iteration 0 complete (ledger +
    5 settled trials), iteration 1 killed after 2 of 5 settlements (no ledger
    row). Pre-fix, --resume reused rep/settlement ids and silently kept the
    stale scores; post-fix the redo takes fresh reps and never skips."""
    import uuid as _uuid

    from mloop.evals.model import TrialOutcome, TrialRecord

    store = Store(workspace / ".mloop" / "mloop.db")
    try:
        store.append_ledger(workspace / ".mloop", goal_id, {
            "iter": 0, "change": "wrote 1 file(s): calculator.py", "signal_value": "1.0000",
            "decision": "keep", "evidence_ref": "no-evidence", "best_pointer": 0,
        })
        task_ids = [f"task-00{i}" for i in range(1, 6)]
        for index, task_id in enumerate(task_ids):
            store.record_trial_settlement(TrialRecord(
                trial_id=str(_uuid.uuid4()), eval_id=eval_id, variant=variant, task_id=task_id,
                rep=0, outcome=TrialOutcome.SCORED, score=1.0, tokens_in=10, tokens_out=10,
                evidence_digest=f"deadbeef-iter0-{task_id}",
                settlement_id=f"{goal_id}:{variant}:{task_id}:0",
            ))
        for task_id in task_ids[:2]:  # partial iteration 1: killed mid-settlement
            store.record_trial_settlement(TrialRecord(
                trial_id=str(_uuid.uuid4()), eval_id=eval_id, variant=variant, task_id=task_id,
                rep=1, outcome=TrialOutcome.SCORED, score=0.5, tokens_in=20, tokens_out=20,
                evidence_digest=f"deadbeef-iter1-partial-{task_id}",
                settlement_id=f"{goal_id}:{variant}:{task_id}:1",
            ))
        goal = store.get_goal(goal_id)
        assert goal is not None
    finally:
        store.close()


def test_f01_resume_redoes_partial_iteration_on_fresh_reps(tmp_path: Path, monkeypatch) -> None:
    """Kill inside the settlement window, then resume: no skipped settlements,
    no stale-score rows masquerading as the redo, ledger/trial/evidence all
    from one generation (F-01)."""
    workspace, goal_id = _prepare(tmp_path, budget_rounds=4)
    _plant_partial_iteration(workspace, goal_id, "demo-fix", "candidate")

    store = Store(workspace / ".mloop" / "mloop.db")
    try:
        before = store.list_trials(eval_id="demo-fix", variant="candidate")
        assert len(before) == 7  # 5 complete + 2 partial
        assert max(t.rep for t in before) == 1
    finally:
        store.close()

    responses = [text_response("redo") for _ in range(40)]
    monkeypatch.setattr(cli, "_build_model_client", lambda: FakeModelClient(responses=list(responses)))
    previous = os.getcwd()
    os.chdir(workspace)
    import contextlib
    import io

    buffer = io.StringIO()
    try:
        with contextlib.redirect_stdout(buffer):
            exit_code = cli.main(["--json", "run", "--goal", goal_id, "--variant", "candidate",
                                  "--resume", "--patience", "99"])
    finally:
        os.chdir(previous)
    assert exit_code == 0
    payload = json.loads(buffer.getvalue())
    assert payload["outcome"] == "budget_exhausted"

    store = Store(workspace / ".mloop" / "mloop.db")
    try:
        trials = store.list_trials(eval_id="demo-fix", variant="candidate")
        cells = [(t.task_id, t.rep) for t in trials]
        assert len(cells) == len(set(cells)), "duplicate (task, rep) cell = settlement collision"
        reps = sorted({t.rep for t in trials})
        # the redo started at max_rep+1 = 2: partial rows were never reused
        assert reps == [0, 1, 2, 3], f"unexpected rep generations: {reps}"
        rep1_tasks = sorted(t.task_id for t in trials if t.rep == 1)
        assert rep1_tasks == ["task-001", "task-002"], "planted partial rows must stay untouched"
        assert all(t.score == 0.5 for t in trials if t.rep == 1), "partial rows must keep their scores"
        redo_rows = [t for t in trials if t.rep >= 2]
        assert len(redo_rows) == 10, f"redo must settle both iterations fully, got {len(redo_rows)}"

        ledger = store.read_ledger(workspace / ".mloop", goal_id)
        iters = [row["iter"] for row in ledger]
        assert iters == [0, 1, 2], f"ledger must gain iter 1 and 2 exactly once: {iters}"

        # evidence on disk matches the live redo generation's digests
        import hashlib

        for trial in redo_rows:
            evidence_file = workspace / ".mloop" / "runs" / goal_id / str(trial.rep) / f"{trial.task_id}.json"
            assert evidence_file.is_file(), f"missing evidence file for {trial.trial_id}"
            on_disk = hashlib.sha256(evidence_file.read_bytes()).hexdigest()
            assert on_disk == trial.evidence_digest, (
                f"evidence digest mismatch for rep {trial.rep} {trial.task_id}"
            )
        goal = store.get_goal(goal_id)
        assert goal is not None and goal["status"] == "done"
    finally:
        store.close()


def test_f11_resume_best_respects_metric_direction(tmp_path: Path) -> None:
    """F-11: a down-metric goal resumes with best = minimum keep score; the
    old hard-coded 'up' comparison would seed the maximum and flip keep/revert
    on the first redo iteration."""
    from types import SimpleNamespace

    from mloop import cli as mloop_cli
    from mloop.storage import Store

    workspace = tmp_path / "repo"
    (workspace / ".mloop" / "ledgers" / "g-down").mkdir(parents=True)
    ledger = workspace / ".mloop" / "ledgers" / "g-down" / "ledger.jsonl"
    rows = [
        {"iter": 0, "change": "c", "signal_value": "5.0000", "decision": "keep",
         "evidence_ref": "no-evidence", "best_pointer": 0},
        {"iter": 1, "change": "c", "signal_value": "3.0000", "decision": "keep",
         "evidence_ref": "no-evidence", "best_pointer": 1},
    ]
    ledger.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    store = Store(workspace / ".mloop" / "mloop.db")
    try:
        store.insert_goal({"goal_id": "g-down", "title": "down", "eval_id": "e"})
        goal = store.get_goal("g-down")
        assert goal is not None
        eval_obj = SimpleNamespace(eval_id="e")
        done, _consumed, next_iter, best_down, best_iter_down, _ = mloop_cli._resume_state(
            store, workspace / ".mloop", goal, eval_obj, "cand", direction="down")
        assert (best_down, best_iter_down) == (3.0, 1), "down metric must keep the minimum"
        _, _, _, best_up, best_iter_up, _ = mloop_cli._resume_state(
            store, workspace / ".mloop", goal, eval_obj, "cand", direction="up")
        assert (best_up, best_iter_up) == (5.0, 0), "up metric must keep the maximum"
        assert (done, next_iter) == (0, 2)
    finally:
        store.close()
