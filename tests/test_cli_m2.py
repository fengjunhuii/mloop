"""M2 CLI surface: GAP-1 fix, approve TTY gate, halt/unhalt, budget, audit, run gates."""

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "fixtures"))
sys.path.insert(0, str(Path(__file__).parent))

from fake_provider import FakeModelClient, text_response

from helpers_evals import make_eval_dir
from mloop import cli
from mloop.approvals import decide, read_audit, request_approval
from mloop.storage import Store


def _run(monkeypatch, argv: list[str], cwd: Path | None = None, expect: int | None = None):
    if cwd is not None:
        monkeypatch.chdir(cwd)
    code = cli.main(argv)
    if expect is not None:
        assert code == expect, f"exit {code} != {expect} for {argv}"
    return code


def _repo(monkeypatch, tmp_path: Path) -> Path:
    workspace = tmp_path / "repo"
    workspace.mkdir()
    (workspace / "calculator.py").write_text(
        "def add(a, b):\n    raise NotImplementedError\n", encoding="utf-8"
    )
    _run(monkeypatch, ["init"], cwd=workspace, expect=0)
    return workspace


def _frozen_eval(monkeypatch, workspace: Path, tmp_path: Path, eval_id: str = "demo-fix") -> str:
    source = make_eval_dir(tmp_path / f"evalsrc-{eval_id}")
    _run(monkeypatch, ["eval", "new", eval_id, "--tasks-dir", str(source)], cwd=workspace, expect=0)
    _run(monkeypatch, ["eval", "check", eval_id], cwd=workspace, expect=0)
    _run(monkeypatch, ["eval", "freeze", eval_id, "--yes"], cwd=workspace, expect=0)
    return eval_id


# ---------------------------------------------------------------- TASK-1: GAP-1


def test_gap1_frozen_check_keeps_frozen(tmp_path: Path, monkeypatch) -> None:
    workspace = _repo(monkeypatch, tmp_path)
    eval_id = _frozen_eval(monkeypatch, workspace, tmp_path)
    _run(monkeypatch, ["eval", "check", eval_id], cwd=workspace, expect=0)
    eval_obj = json.loads((workspace / ".mloop" / "evals" / eval_id / "eval.json").read_text(encoding="utf-8"))
    assert eval_obj["validity"] == "frozen"
    store = Store(workspace / ".mloop" / "mloop.db")
    row = store.get_eval_row(eval_id)
    store.close()
    assert row is not None and row["validity"] == "frozen"


def test_gap1_frozen_then_tamper_still_detected(tmp_path: Path, monkeypatch) -> None:
    workspace = _repo(monkeypatch, tmp_path)
    eval_id = _frozen_eval(monkeypatch, workspace, tmp_path)
    _run(monkeypatch, ["eval", "check", eval_id], cwd=workspace, expect=0)  # clean check keeps frozen
    task_file = workspace / ".mloop" / "evals" / eval_id / "tasks" / "task-001.json"
    task_file.write_text(task_file.read_text(encoding="utf-8").replace("2", "3"), encoding="utf-8")
    _run(monkeypatch, ["eval", "check", eval_id], cwd=workspace, expect=1)  # X5 chain intact
    eval_obj = json.loads((workspace / ".mloop" / "evals" / eval_id / "eval.json").read_text(encoding="utf-8"))
    assert eval_obj["validity"] == "invalid"


def test_gap1_draft_check_still_becomes_valid(tmp_path: Path, monkeypatch) -> None:
    workspace = _repo(monkeypatch, tmp_path)
    source = make_eval_dir(tmp_path / "evalsrc-draft")
    _run(monkeypatch, ["eval", "new", "demo-draft", "--tasks-dir", str(source)], cwd=workspace, expect=0)
    _run(monkeypatch, ["eval", "check", "demo-draft"], cwd=workspace, expect=0)
    eval_obj = json.loads((workspace / ".mloop" / "evals" / "demo-draft" / "eval.json").read_text(encoding="utf-8"))
    assert eval_obj["validity"] == "valid"


# ---------------------------------------------------------------- TASK-6: approve CLI + TTY gate (AC-M2-7)


def test_approve_non_tty_refused_state_unchanged(tmp_path: Path, monkeypatch) -> None:
    workspace = _repo(monkeypatch, tmp_path)
    store = Store(workspace / ".mloop" / "mloop.db")
    store.insert_goal({"goal_id": "g-ap", "title": "t", "eval_id": "demo"})
    row = request_approval(store, workspace / ".mloop", "g-ap", "write_file", {"path": "a.txt"})
    store.close()

    monkeypatch.setattr("sys.stdin", type("Pipe", (), {"isatty": lambda self: False})())
    code = _run(monkeypatch, ["approve", "y", row["approval_id"]], cwd=workspace)
    assert code == 2
    store = Store(workspace / ".mloop" / "mloop.db")
    after = store.get_approval(row["approval_id"])
    store.close()
    assert after is not None and after["decision"] is None  # state unchanged


def test_approve_decide_via_api_three_ways(tmp_path: Path, monkeypatch) -> None:
    workspace = _repo(monkeypatch, tmp_path)
    store = Store(workspace / ".mloop" / "mloop.db")
    store.insert_goal({"goal_id": "g-3", "title": "t", "eval_id": "demo"})
    mloop_dir = workspace / ".mloop"
    rows = [
        request_approval(store, mloop_dir, "g-3", "write_file", {"path": "a.txt"}),
        request_approval(store, mloop_dir, "g-3", "write_file", {"path": "b.txt"}),
        request_approval(store, mloop_dir, "g-3", "write_file", {"path": "c.txt"}),
    ]
    decide(store, mloop_dir, rows[0]["approval_id"], "approved")
    decide(store, mloop_dir, rows[1]["approval_id"], "denied")
    decide(store, mloop_dir, rows[2]["approval_id"], "always_deny")
    assert store.pending_approval_count() == 0
    assert store.has_always_deny("g-3", "write_file")
    store.close()
    _run(monkeypatch, ["approve", "list", "--all"], cwd=workspace, expect=0)
    _run(monkeypatch, ["approve", "show", rows[0]["approval_id"]], cwd=workspace, expect=0)


def test_approve_unknown_id_exit2(tmp_path: Path, monkeypatch) -> None:
    workspace = _repo(monkeypatch, tmp_path)
    monkeypatch.setattr("sys.stdin", type("Pipe", (), {"isatty": lambda self: False})())
    assert _run(monkeypatch, ["approve", "y", "apr-nope"], cwd=workspace) == 2


# ---------------------------------------------------------------- TASK-7: halt / unhalt


def test_halt_blocks_run_and_new_goals(tmp_path: Path, monkeypatch) -> None:
    workspace = _repo(monkeypatch, tmp_path)
    eval_id = _frozen_eval(monkeypatch, workspace, tmp_path)
    _run(monkeypatch, ["goal", "new", "--title", "g", "--eval", eval_id], cwd=workspace, expect=0)
    goals = json.loads(_capture_json(monkeypatch, ["--json", "goal", "list"], workspace))
    goal_id = goals["goals"][0]["goal_id"]

    _run(monkeypatch, ["halt"], cwd=workspace, expect=0)
    assert _run(monkeypatch, ["run", "--goal", goal_id, "--termination", "dry"], cwd=workspace) == 2
    _run(monkeypatch, ["goal", "new", "--title", "post-halt", "--eval", eval_id], cwd=workspace, expect=0)
    store = Store(workspace / ".mloop" / "mloop.db")
    row = store.get_goal(store.list_goals()[-1]["goal_id"])
    store.close()
    assert row is not None and row["kill_flag"] == 1  # inherited
    _run(monkeypatch, ["unhalt"], cwd=workspace, expect=0)
    _run(monkeypatch, ["run", "--goal", goal_id, "--termination", "dry"], cwd=workspace, expect=0)
    audit_actions = [row["action"] for row in read_audit(workspace / ".mloop")]
    assert "halt" in audit_actions and "unhalt" in audit_actions


def _capture_json(monkeypatch, argv: list[str], cwd: Path) -> str:
    import contextlib
    import io

    monkeypatch.chdir(cwd)
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        cli.main(argv)
    return buf.getvalue()


# ---------------------------------------------------------------- TASK-8: run gate upgrades


def test_run_transitions_draft_running_then_done(tmp_path: Path, monkeypatch) -> None:
    workspace = _repo(monkeypatch, tmp_path)
    eval_id = _frozen_eval(monkeypatch, workspace, tmp_path)
    _run(monkeypatch, ["goal", "new", "--title", "lifecycle", "--eval", eval_id, "--budget-rounds", "2"], cwd=workspace, expect=0)
    goal_id = json.loads(_capture_json(monkeypatch, ["--json", "goal", "list"], workspace))["goals"][0]["goal_id"]

    responses = [text_response(f"iter {i}") for i in range(8)]
    monkeypatch.setattr(cli, "_build_model_client", lambda: FakeModelClient(responses=list(responses)))
    code = _run(monkeypatch, ["run", "--goal", goal_id, "--variant", "cand"], cwd=workspace)
    assert code == 0
    store = Store(workspace / ".mloop" / "mloop.db")
    row = store.get_goal(goal_id)
    store.close()
    # budget exhaustion (2/2 rounds) is the terminal stop: wrap-up fires, goal closes out
    assert row is not None and row["status"] == "done"


def test_run_patience_completion_keeps_running(tmp_path: Path, monkeypatch) -> None:
    """A patience plateau is not terminal: the goal stays running for another variant."""
    workspace = _repo(monkeypatch, tmp_path)
    eval_id = _frozen_eval(monkeypatch, workspace, tmp_path)
    _run(monkeypatch, ["goal", "new", "--title", "plateau", "--eval", eval_id], cwd=workspace, expect=0)
    goal_id = json.loads(_capture_json(monkeypatch, ["--json", "goal", "list"], workspace))["goals"][0]["goal_id"]
    responses = [text_response(f"iter {i}") for i in range(6)]
    monkeypatch.setattr(cli, "_build_model_client", lambda: FakeModelClient(responses=list(responses)))
    _run(monkeypatch, ["run", "--goal", goal_id, "--variant", "cand", "--patience", "2"], cwd=workspace, expect=0)
    store = Store(workspace / ".mloop" / "mloop.db")
    row = store.get_goal(goal_id)
    store.close()
    assert row is not None and row["status"] == "running"


def test_run_kill_switch_midrun_pauses(tmp_path: Path, monkeypatch) -> None:
    workspace = _repo(monkeypatch, tmp_path)
    eval_id = _frozen_eval(monkeypatch, workspace, tmp_path)
    _run(monkeypatch, ["goal", "new", "--title", "haltrun", "--eval", eval_id, "--budget-rounds", "8"], cwd=workspace, expect=0)
    goal_id = json.loads(_capture_json(monkeypatch, ["--json", "goal", "list"], workspace))["goals"][0]["goal_id"]

    class KillAfterTwo:
        def __init__(self) -> None:
            self.calls = 0

        def complete(self, request):
            self.calls += 1
            if self.calls >= 2:
                store = Store(workspace / ".mloop" / "mloop.db")
                store.set_global_flag("kill_flag", "1")
                store.close()
            return text_response("working")

    killer = KillAfterTwo()
    monkeypatch.setattr(cli, "_build_model_client", lambda: killer)
    code = _run(monkeypatch, ["run", "--goal", goal_id, "--variant", "cand"], cwd=workspace)
    assert code == 0
    store = Store(workspace / ".mloop" / "mloop.db")
    row = store.get_goal(goal_id)
    store.close()
    assert row is not None
    assert row["status"] == "paused"
    assert row["pause_reason"] == "kill_switch"
    actions = [row["action"] for row in read_audit(workspace / ".mloop")]
    assert "kill_switch_stop" in actions
    assert "iteration_claim" in actions


def test_run_crash_breaker_blocks_after_three(tmp_path: Path, monkeypatch) -> None:
    from mloop.errors import ModelCallError

    workspace = _repo(monkeypatch, tmp_path)
    eval_id = _frozen_eval(monkeypatch, workspace, tmp_path)
    _run(monkeypatch, ["goal", "new", "--title", "breaker", "--eval", eval_id, "--budget-rounds", "8"], cwd=workspace, expect=0)
    goal_id = json.loads(_capture_json(monkeypatch, ["--json", "goal", "list"], workspace))["goals"][0]["goal_id"]

    class AlwaysFails:
        def complete(self, request):
            raise ModelCallError("provider down")

    monkeypatch.setattr(cli, "_build_model_client", lambda: AlwaysFails())
    for attempt in range(2):
        code = _run(monkeypatch, ["run", "--goal", goal_id, "--variant", "cand", "--resume"], cwd=workspace)
        assert code == 2  # crash is an environment failure exit
    third = _run(monkeypatch, ["run", "--goal", goal_id, "--variant", "cand", "--resume"], cwd=workspace)
    assert third == 1  # the breaker trip is a finding (blocked), not an environment error
    store = Store(workspace / ".mloop" / "mloop.db")
    row = store.get_goal(goal_id)
    ledger = store.read_ledger(workspace / ".mloop", goal_id)
    store.close()
    assert row is not None and row["status"] == "blocked"
    assert len([r for r in ledger if r["decision"] == "crash"]) == 3
    _run(monkeypatch, ["goal", "unblock", goal_id], cwd=workspace, expect=0)


def test_run_unscored_breaker_blocks(tmp_path: Path, monkeypatch) -> None:
    """X9: three consecutive unscored iterations trip the breaker."""
    from mloop.llm.types import LLMResponse, StopReason
    from mloop.messages import TextPart
    from mloop.types import TokenUsage

    workspace = _repo(monkeypatch, tmp_path)
    eval_id = _frozen_eval(monkeypatch, workspace, tmp_path)
    _run(monkeypatch, ["goal", "new", "--title", "unscored", "--eval", eval_id, "--budget-rounds", "8"], cwd=workspace, expect=0)
    goal_id = json.loads(_capture_json(monkeypatch, ["--json", "goal", "list"], workspace))["goals"][0]["goal_id"]

    class ScoreBreaker:
        """Deletes the scored module each turn so no task scores (all runtime_failure
        -> aggregate None -> unscored ledger decisions)."""

        def complete(self, request):
            target = Path.cwd() / "calculator.py"
            if target.exists():
                target.unlink()
            return LLMResponse(
                parts=(TextPart("broke it"),),
                stop_reason=StopReason.END_TURN,
                usage=TokenUsage(input_tokens=1, output_tokens=1),
            )

    monkeypatch.setattr(cli, "_build_model_client", lambda: ScoreBreaker())
    _run(monkeypatch, ["run", "--goal", goal_id, "--variant", "cand"], cwd=workspace)
    store = Store(workspace / ".mloop" / "mloop.db")
    row = store.get_goal(goal_id)
    ledger = store.read_ledger(workspace / ".mloop", goal_id)
    store.close()
    assert row is not None and row["status"] == "blocked"
    unscored = [r for r in ledger if r["decision"] == "unscored"]
    assert len(unscored) == 3


def test_run_budget_warn_downgrades_to_report_only(tmp_path: Path, monkeypatch) -> None:
    workspace = _repo(monkeypatch, tmp_path)
    eval_id = _frozen_eval(monkeypatch, workspace, tmp_path)
    # 5 rounds: warn hits at 4/5 = 80% -> downgrade instead of running the 5th
    _run(monkeypatch, ["goal", "new", "--title", "warn", "--eval", eval_id, "--budget-rounds", "5"], cwd=workspace, expect=0)
    goal_id = json.loads(_capture_json(monkeypatch, ["--json", "goal", "list"], workspace))["goals"][0]["goal_id"]
    responses = [text_response(f"iter {i}") for i in range(8)]
    monkeypatch.setattr(cli, "_build_model_client", lambda: FakeModelClient(responses=list(responses)))
    code = _run(monkeypatch, ["run", "--goal", goal_id, "--variant", "cand", "--patience", "99"], cwd=workspace)
    assert code == 0
    store = Store(workspace / ".mloop" / "mloop.db")
    row = store.get_goal(goal_id)
    ledger = store.read_ledger(workspace / ".mloop", goal_id)
    store.close()
    assert row is not None and row["status"] == "report_only"
    assert len(ledger) == 4
    # budget raise is the legal report_only -> running edge
    _run(monkeypatch, ["budget", "raise", goal_id, "--rounds", "10", "--yes"], cwd=workspace, expect=0)
    store = Store(workspace / ".mloop" / "mloop.db")
    row = store.get_goal(goal_id)
    store.close()
    assert row is not None and row["status"] == "running"


# ---------------------------------------------------------------- TASK-10: budget / audit / repair cap


def test_budget_show_and_raise_double_confirm(tmp_path: Path, monkeypatch) -> None:
    workspace = _repo(monkeypatch, tmp_path)
    eval_id = _frozen_eval(monkeypatch, workspace, tmp_path)
    _run(monkeypatch, ["goal", "new", "--title", "b", "--eval", eval_id], cwd=workspace, expect=0)
    goal_id = json.loads(_capture_json(monkeypatch, ["--json", "goal", "list"], workspace))["goals"][0]["goal_id"]
    _run(monkeypatch, ["budget", "show", goal_id], cwd=workspace, expect=0)
    assert _run(monkeypatch, ["budget", "raise", goal_id, "--rounds", "16"], cwd=workspace) == 2  # no --yes
    assert _run(monkeypatch, ["budget", "raise", goal_id, "--rounds", "4", "--yes"], cwd=workspace) == 2  # must exceed
    _run(monkeypatch, ["budget", "raise", goal_id, "--rounds", "16", "--yes"], cwd=workspace, expect=0)


def test_audit_export_includes_approvals_and_ledgers(tmp_path: Path, monkeypatch) -> None:
    workspace = _repo(monkeypatch, tmp_path)
    eval_id = _frozen_eval(monkeypatch, workspace, tmp_path)
    _run(monkeypatch, ["goal", "new", "--title", "a", "--eval", eval_id], cwd=workspace, expect=0)
    goal_id = json.loads(_capture_json(monkeypatch, ["--json", "goal", "list"], workspace))["goals"][0]["goal_id"]
    store = Store(workspace / ".mloop" / "mloop.db")
    request_approval(store, workspace / ".mloop", goal_id, "write_file", {"path": "x"})
    store.close()
    raw = _capture_json(monkeypatch, ["--json", "audit"], workspace)
    payload = json.loads(raw)
    assert payload["approvals"] and payload["goals"] and "ledgers" in payload


def test_repair_attempt_cap_three(tmp_path: Path, monkeypatch) -> None:
    workspace = _repo(monkeypatch, tmp_path)
    eval_id = _frozen_eval(monkeypatch, workspace, tmp_path)
    judge_file = workspace / ".mloop" / "evals" / eval_id / "judge.py"

    def tamper() -> None:
        judge_file.write_text(judge_file.read_text(encoding="utf-8") + "\n# tamper\n", encoding="utf-8")

    tamper()
    _run(monkeypatch, ["eval", "check", eval_id], cwd=workspace, expect=1)  # frozen tamper -> invalid (X5)
    _run(monkeypatch, ["eval", "repair", eval_id, "--reason", "fix judge comment"], cwd=workspace, expect=0)
    # two more historical attempts land in the repair-attempt ledger (F5.2)
    audit_file = workspace / ".mloop" / "audit.jsonl"
    with audit_file.open("a", encoding="utf-8") as handle:
        for attempt in (2, 3):
            handle.write(json.dumps({"action": "eval_repair", "eval_id": eval_id, "ts": attempt}) + "\n")
    _run(monkeypatch, ["eval", "freeze", eval_id, "--yes"], cwd=workspace, expect=0)  # re-freeze the repaired eval
    tamper()
    _run(monkeypatch, ["eval", "check", eval_id], cwd=workspace, expect=1)  # invalid again (X5)
    assert _run(monkeypatch, ["eval", "repair", eval_id, "--reason", "one too many"], cwd=workspace) == 2


# ---------------------------------------------------------------- TASK-11: doctor CLI three tiers


def test_doctor_exit_codes_three_tiers(tmp_path: Path, monkeypatch) -> None:
    # tier 2: no workspace at all
    bare = tmp_path / "bare"
    bare.mkdir()
    assert _run(monkeypatch, ["doctor"], cwd=bare) == 2

    # healthy tier: init + frozen eval + goal (no warnings)
    workspace = _repo(monkeypatch, tmp_path)
    eval_id = _frozen_eval(monkeypatch, workspace, tmp_path)
    _run(monkeypatch, ["goal", "new", "--title", "healthy", "--eval", eval_id], cwd=workspace, expect=0)
    _run(monkeypatch, ["doctor"], cwd=workspace, expect=0)

    # warning tier: a pending approval drags the exit to 1
    store = Store(workspace / ".mloop" / "mloop.db")
    goal_id = store.list_goals()[0]["goal_id"]
    request_approval(store, workspace / ".mloop", goal_id, "write_file", {"path": "x"})
    store.close()
    assert _run(monkeypatch, ["doctor"], cwd=workspace, expect=1)


def test_lifecycle_transitions_guarded_via_cli(tmp_path: Path, monkeypatch) -> None:
    workspace = _repo(monkeypatch, tmp_path)
    eval_id = _frozen_eval(monkeypatch, workspace, tmp_path)
    _run(monkeypatch, ["goal", "new", "--title", "guard", "--eval", eval_id], cwd=workspace, expect=0)
    goal_id = json.loads(_capture_json(monkeypatch, ["--json", "goal", "list"], workspace))["goals"][0]["goal_id"]
    assert _run(monkeypatch, ["goal", "archive", goal_id], cwd=workspace) == 2  # draft -> archived illegal
    _run(monkeypatch, ["goal", "pause", goal_id], cwd=workspace, expect=0)  # draft -> paused legal
    _run(monkeypatch, ["goal", "archive", goal_id, "--yes"], cwd=workspace, expect=0)  # paused -> archived legal


# ---------------------------------------------------------------- r9 review fixes: F-03 / F-05 / F-06 / F-12 / F-02


def test_f03_draft_resume_without_eval_refused(tmp_path: Path, monkeypatch) -> None:
    """spec 4.2: the draft->running edge requires a bound eval; a bare
    lifecycle resume must not bypass that precondition (F-03)."""
    workspace = _repo(monkeypatch, tmp_path)
    _run(monkeypatch, ["goal", "new", "--title", "no eval"], cwd=workspace, expect=0)
    goal_id = json.loads(_capture_json(monkeypatch, ["--json", "goal", "list"], workspace))["goals"][0]["goal_id"]
    assert _run(monkeypatch, ["goal", "resume", goal_id], cwd=workspace) == 2
    assert _run(monkeypatch, ["goal", "unblock", goal_id], cwd=workspace) == 2
    store = Store(workspace / ".mloop" / "mloop.db")
    row = store.get_goal(goal_id)
    store.close()
    assert row is not None and row["status"] == "draft"  # refused, state unchanged


def test_f05_dry_leaves_goal_and_approvals_untouched(tmp_path: Path, monkeypatch) -> None:
    """dry is a validation pass: no lifecycle flip, no approved-write apply (F-05)."""
    workspace = _repo(monkeypatch, tmp_path)
    eval_id = _frozen_eval(monkeypatch, workspace, tmp_path)
    _run(monkeypatch, ["goal", "new", "--title", "dry check", "--eval", eval_id], cwd=workspace, expect=0)
    goal_id = json.loads(_capture_json(monkeypatch, ["--json", "goal", "list"], workspace))["goals"][0]["goal_id"]

    store = Store(workspace / ".mloop" / "mloop.db")
    try:
        row = request_approval(store, workspace / ".mloop", goal_id, "write_file",
                               {"path": "dry-applied.txt", "content": "should not land"})
    finally:
        store.close()
    store = Store(workspace / ".mloop" / "mloop.db")
    try:
        decide(store, workspace / ".mloop", row["approval_id"], "approved")
    finally:
        store.close()

    _run(monkeypatch, ["run", "--goal", goal_id, "--variant", "cand", "--termination", "dry",
          "--approval", "required"], cwd=workspace, expect=0)
    assert not (workspace / "dry-applied.txt").exists(), "dry must not apply approved writes"
    audit_actions = [r["action"] for r in read_audit(workspace / ".mloop")]
    assert "approval_applied" not in audit_actions
    store = Store(workspace / ".mloop" / "mloop.db")
    goal_row = store.get_goal(goal_id)
    store.close()
    assert goal_row is not None and goal_row["status"] == "draft", "dry must not flip draft -> running"


def test_f06_goal_lease_requires_force(tmp_path: Path, monkeypatch) -> None:
    """spec 5.3 contract: `goal lease --force`; bare lease must not silently
    take over (F-06)."""
    workspace = _repo(monkeypatch, tmp_path)
    _run(monkeypatch, ["goal", "new", "--title", "leased"], cwd=workspace, expect=0)
    goal_id = json.loads(_capture_json(monkeypatch, ["--json", "goal", "list"], workspace))["goals"][0]["goal_id"]
    assert _run(monkeypatch, ["goal", "lease", goal_id], cwd=workspace) == 2  # no flag -> refused
    _run(monkeypatch, ["goal", "lease", goal_id, "--force"], cwd=workspace, expect=0)
    audit_actions = [r["action"] for r in read_audit(workspace / ".mloop")]
    assert "lease_force" in audit_actions
    store = Store(workspace / ".mloop" / "mloop.db")
    row = store.get_goal(goal_id)
    store.close()
    assert row is not None and row["lease_owner"] and row["lease_owner"].startswith("forced:")


def test_f12_approve_y_with_always_refused(tmp_path: Path, monkeypatch) -> None:
    """y + --always is a contradiction: refuse it instead of silently
    ignoring the flag (F-12)."""
    workspace = _repo(monkeypatch, tmp_path)
    monkeypatch.setattr("sys.stdin", type("Pipe", (), {"isatty": lambda self: False})())
    store = Store(workspace / ".mloop" / "mloop.db")
    store.insert_goal({"goal_id": "g-always", "title": "t", "eval_id": "demo"})
    row = request_approval(store, workspace / ".mloop", "g-always", "write_file", {"path": "a.txt"})
    store.close()
    assert _run(monkeypatch, ["approve", "y", row["approval_id"], "--always"], cwd=workspace) == 2
    store = Store(workspace / ".mloop" / "mloop.db")
    after = store.get_approval(row["approval_id"])
    store.close()
    assert after is not None and after["decision"] is None  # nothing decided


def test_f02_resume_refuses_live_holder_lease(tmp_path: Path, monkeypatch) -> None:
    """--resume must not take over a lease held by a live process (F-02, X10)."""
    workspace = _repo(monkeypatch, tmp_path)
    eval_id = _frozen_eval(monkeypatch, workspace, tmp_path)
    _run(monkeypatch, ["goal", "new", "--title", "held", "--eval", eval_id], cwd=workspace, expect=0)
    goal_id = json.loads(_capture_json(monkeypatch, ["--json", "goal", "list"], workspace))["goals"][0]["goal_id"]
    from mloop.goals import lease_owner_tag

    store = Store(workspace / ".mloop" / "mloop.db")
    try:
        # this test process is alive while the CLI runs -> holder is live
        assert store.acquire_lease(goal_id, owner=lease_owner_tag("run"), ttl_seconds=600)
    finally:
        store.close()
    assert _run(monkeypatch, ["run", "--goal", goal_id, "--variant", "cand", "--resume"], cwd=workspace) == 2
    store = Store(workspace / ".mloop" / "mloop.db")
    row = store.get_goal(goal_id)
    store.close()
    assert row is not None and row["lease_owner"].startswith("run:")  # takeover did not happen


def test_f02_resume_takes_over_dead_holder_and_expired_lease(tmp_path: Path, monkeypatch) -> None:
    """Dead-PID tag and expired TTL are the two legal takeover shapes."""
    workspace = _repo(monkeypatch, tmp_path)
    eval_id = _frozen_eval(monkeypatch, workspace, tmp_path)
    _run(monkeypatch, ["goal", "new", "--title", "dead holder", "--eval", eval_id, "--budget-rounds", "2"],
         cwd=workspace, expect=0)
    goal_id = json.loads(_capture_json(monkeypatch, ["--json", "goal", "list"], workspace))["goals"][0]["goal_id"]
    from mloop.goals import pid_alive

    dead_pid = 999999
    if pid_alive(dead_pid):  # pragma: no cover - exotic PID reuse guard
        dead_pid = -1
    now = int(time.time())
    store = Store(workspace / ".mloop" / "mloop.db")
    try:
        assert store.acquire_lease(goal_id, owner=f"run:{dead_pid}:{now}", ttl_seconds=600)
    finally:
        store.close()
    responses = [text_response("iter") for _ in range(8)]
    monkeypatch.setattr(cli, "_build_model_client", lambda: FakeModelClient(responses=list(responses)))
    _run(monkeypatch, ["run", "--goal", goal_id, "--variant", "cand", "--resume", "--patience", "9"],
         cwd=workspace, expect=0)
    audit_actions = [r["action"] for r in read_audit(workspace / ".mloop")]
    assert "lease_force_resume" in audit_actions

    # expired-TTL leg: hold with a live owner but an already-expired lease
    _run(monkeypatch, ["goal", "new", "--title", "expired holder", "--eval", eval_id, "--budget-rounds", "2"],
         cwd=workspace, expect=0)
    goal2 = json.loads(_capture_json(monkeypatch, ["--json", "goal", "list"], workspace))["goals"][-1]["goal_id"]
    from mloop.goals import lease_owner_tag

    store = Store(workspace / ".mloop" / "mloop.db")
    try:
        assert store.acquire_lease(goal2, owner=lease_owner_tag("run"), ttl_seconds=600)
        store.update_goal(goal2, lease_until=now - 1)  # force the TTL into the past
    finally:
        store.close()
    _run(monkeypatch, ["run", "--goal", goal2, "--variant", "cand", "--resume", "--patience", "9"],
         cwd=workspace, expect=0)
    store = Store(workspace / ".mloop" / "mloop.db")
    rows = store.list_goals()
    store.close()
    resumed = [g for g in rows if g["goal_id"] == goal2]
    assert resumed and resumed[0]["status"] in ("running", "done", "report_only")


def test_f01_fresh_run_on_superseded_cell_takes_fresh_reps(tmp_path: Path, monkeypatch) -> None:
    """spec trials: 重跑 = 旧行 superseded + rep+1 新行；fresh run on a
    superseded-only cell must not collide on UNIQUE(eval,variant,task,rep)."""
    import uuid as _uuid

    from mloop.evals.model import TrialOutcome, TrialRecord

    workspace = _repo(monkeypatch, tmp_path)
    eval_id = _frozen_eval(monkeypatch, workspace, tmp_path)
    _run(monkeypatch, ["goal", "new", "--title", "rerun cell", "--eval", eval_id, "--budget-rounds", "2"],
         cwd=workspace, expect=0)
    goal_id = json.loads(_capture_json(monkeypatch, ["--json", "goal", "list"], workspace))["goals"][0]["goal_id"]
    store = Store(workspace / ".mloop" / "mloop.db")
    try:
        for index in range(1, 6):
            task_id = f"task-00{index}"
            store.record_trial_settlement(TrialRecord(
                trial_id=str(_uuid.uuid4()), eval_id=eval_id, variant="cand", task_id=task_id,
                rep=0, outcome=TrialOutcome.SCORED, score=1.0, superseded=1,
                evidence_digest=f"deadbeef-superseded-{task_id}",
                settlement_id=f"{goal_id}:cand:{task_id}:0",
            ))
    finally:
        store.close()
    responses = [text_response("rerun") for _ in range(8)]
    monkeypatch.setattr(cli, "_build_model_client", lambda: FakeModelClient(responses=list(responses)))
    _run(monkeypatch, ["run", "--goal", goal_id, "--variant", "cand", "--patience", "9"], cwd=workspace, expect=0)
    store = Store(workspace / ".mloop" / "mloop.db")
    try:
        trials = store.list_trials(eval_id=eval_id, variant="cand")
        cells = [(t.task_id, t.rep) for t in trials]
        assert len(cells) == len(set(cells)), "rep collision = UNIQUE violation"
        assert sorted({t.rep for t in trials}) == [0, 1, 2], "fresh run must land at rep+1, not rep 0"
        assert all(t.superseded == 1 for t in trials if t.rep == 0)
        assert all(t.superseded == 0 for t in trials if t.rep >= 1)
    finally:
        store.close()


# ---------------------------------------------------------------- R-A finding 3 (M2 first fix): lease-lost wiring


def test_run_lease_lost_stops_and_audits(tmp_path: Path, monkeypatch) -> None:
    workspace = _repo(monkeypatch, tmp_path)
    eval_id = _frozen_eval(monkeypatch, workspace, tmp_path)
    _run(monkeypatch, ["goal", "new", "--title", "lostlease", "--eval", eval_id, "--budget-rounds", "8"], cwd=workspace, expect=0)
    goal_id = json.loads(_capture_json(monkeypatch, ["--json", "goal", "list"], workspace))["goals"][0]["goal_id"]

    class LostHeartbeat:
        def __init__(self, *args: object, **kwargs: object) -> None:
            self.started = False

        def start(self) -> None:
            self.started = True

        @property
        def lost(self) -> bool:
            return self.started

        def stop(self) -> None:
            pass

    monkeypatch.setattr(cli, "LeaseHeartbeat", LostHeartbeat)
    monkeypatch.setattr(cli, "_build_model_client", lambda: FakeModelClient(responses=[text_response("work") for _ in range(4)]))
    code = _run(monkeypatch, ["run", "--goal", goal_id, "--variant", "cand"], cwd=workspace)
    assert code == 2  # lease lost = environment failure, same family as crash
    payload_rows = read_audit(workspace / ".mloop")
    assert "lease_lost" in [row["action"] for row in payload_rows]
    store = Store(workspace / ".mloop" / "mloop.db")
    try:
        trials = store.list_trials(eval_id=eval_id, variant="cand")
        assert trials == [], "no iteration may run once the lease is lost"
    finally:
        store.close()


def test_run_heartbeat_wired_on_normal_run(tmp_path: Path, monkeypatch) -> None:
    workspace = _repo(monkeypatch, tmp_path)
    eval_id = _frozen_eval(monkeypatch, workspace, tmp_path)
    _run(monkeypatch, ["goal", "new", "--title", "hbwire", "--eval", eval_id, "--budget-rounds", "1"], cwd=workspace, expect=0)
    started: list[bool] = []

    class RecordingHeartbeat:
        def __init__(self, *args: object, **kwargs: object) -> None:
            pass

        def start(self) -> None:
            started.append(True)

        @property
        def lost(self) -> bool:
            return False

        def stop(self) -> None:
            pass

    monkeypatch.setattr(cli, "LeaseHeartbeat", RecordingHeartbeat)
    _run(monkeypatch, ["run", "--goal", json.loads(_capture_json(monkeypatch, ["--json", "goal", "list"], workspace))["goals"][0]["goal_id"], "--termination", "dry"], cwd=workspace, expect=0)
    # dry returns before the loop, but the heartbeat must already be running
    assert started == [True]


# ---------------------------------------------------------------- AC-M4-9: mloop.toml consumer


def test_ac_m4_9_toml_budget_seed_cli_wins(tmp_path: Path, monkeypatch) -> None:
    from mloop.assets import template_from_json, validate_template

    workspace = _repo(monkeypatch, tmp_path)
    (workspace / ".mloop" / "mloop.toml").write_text(
        "[budget]\nrounds = 2\ntokens = 123456\n", encoding="utf-8"
    )
    # a template that declares no budget: the toml layer is what fills the seed
    bare = validate_template(template_from_json({
        "template_id": "bare",
        "program": "p",
        "artifact_slot": "code",
        "signals": [{"name": "tests", "role": "gate", "direction": "up"}],
        "ledger": "runs/",
        "termination": {"patience": 2},
    }))
    monkeypatch.setattr(cli, "load_template", lambda _id: bare)
    _run(monkeypatch, ["goal", "new", "--title", "seeded"], cwd=workspace, expect=0)
    _run(monkeypatch, ["goal", "new", "--title", "explicit", "--budget-rounds", "5"], cwd=workspace, expect=0)
    store = Store(workspace / ".mloop" / "mloop.db")
    goals = {g["title"]: g for g in store.list_goals()}
    store.close()
    assert goals["seeded"]["budget_rounds"] == 2  # toml beat the 5.4 default 8
    assert goals["seeded"]["budget_tokens"] == 123456
    assert goals["explicit"]["budget_rounds"] == 5  # CLI flag beat the toml seed


def test_ac_m4_9_template_seed_beats_toml(tmp_path: Path, monkeypatch) -> None:
    workspace = _repo(monkeypatch, tmp_path)
    (workspace / ".mloop" / "mloop.toml").write_text(
        "[budget]\nrounds = 6\n", encoding="utf-8"
    )
    # the bundled daily-triage template declares budget_rounds=1 (D-15): the
    # goal-level template declaration beats the workspace toml default
    _run(monkeypatch, ["goal", "new", "--title", "templated", "--template", "daily-triage"], cwd=workspace, expect=0)
    store = Store(workspace / ".mloop" / "mloop.db")
    goals = {g["title"]: g for g in store.list_goals()}
    store.close()
    assert goals["templated"]["budget_rounds"] == 1


def test_ac_m4_9_toml_circuit_breaker_threshold(tmp_path: Path, monkeypatch) -> None:
    from mloop.errors import ModelCallError

    workspace = _repo(monkeypatch, tmp_path)
    eval_id = _frozen_eval(monkeypatch, workspace, tmp_path)
    (workspace / ".mloop" / "mloop.toml").write_text(
        "[runner]\ncrash_circuit = 1\n", encoding="utf-8"
    )
    _run(monkeypatch, ["goal", "new", "--title", "tight-breaker", "--eval", eval_id, "--budget-rounds", "8"], cwd=workspace, expect=0)
    goal_id = json.loads(_capture_json(monkeypatch, ["--json", "goal", "list"], workspace))["goals"][0]["goal_id"]

    class AlwaysFails:
        def complete(self, request):
            raise ModelCallError("provider down")

    monkeypatch.setattr(cli, "_build_model_client", lambda: AlwaysFails())
    code = _run(monkeypatch, ["run", "--goal", goal_id, "--variant", "cand", "--resume"], cwd=workspace)
    assert code == 1  # one crash already trips the toml-tightened breaker (finding exit)
    store = Store(workspace / ".mloop" / "mloop.db")
    row = store.get_goal(goal_id)
    ledger = store.read_ledger(workspace / ".mloop", goal_id)
    store.close()
    assert row is not None and row["status"] == "blocked"
    assert len([r for r in ledger if r["decision"] == "crash"]) == 1


def test_ac_m4_9_toml_step_timeout_reaches_runner(tmp_path: Path, monkeypatch) -> None:
    workspace = _repo(monkeypatch, tmp_path)
    eval_id = _frozen_eval(monkeypatch, workspace, tmp_path)
    (workspace / ".mloop" / "mloop.toml").write_text(
        "[runner]\nstep_timeout_seconds = 123\n", encoding="utf-8"
    )
    _run(monkeypatch, ["goal", "new", "--title", "timeout-probe", "--eval", eval_id, "--budget-rounds", "1"], cwd=workspace, expect=0)
    goal_id = json.loads(_capture_json(monkeypatch, ["--json", "goal", "list"], workspace))["goals"][0]["goal_id"]

    real_runner = cli.EvalRunner
    seen: dict = {}

    class SpyRunner(real_runner):
        def __init__(self, *args, **kwargs):
            seen.update(kwargs)
            super().__init__(*args, **kwargs)

    monkeypatch.setattr(cli, "EvalRunner", SpyRunner)
    # each iteration costs two model calls: one work round + one wrap-up round
    monkeypatch.setattr(
        cli, "_build_model_client",
        lambda: FakeModelClient(responses=[text_response("work"), text_response("wrapup")]),
    )
    _run(monkeypatch, ["run", "--goal", goal_id, "--variant", "cand"], cwd=workspace)
    assert seen.get("timeout_seconds") == 123


def test_ac_m4_9_malformed_toml_is_exit2(tmp_path: Path, monkeypatch) -> None:
    workspace = _repo(monkeypatch, tmp_path)
    (workspace / ".mloop" / "mloop.toml").write_text("budget = [broken\n", encoding="utf-8")
    code = _run(monkeypatch, ["goal", "new", "--title", "nope"], cwd=workspace)
    assert code == 2


def test_ac_m4_9_init_template_carries_runner_defaults(tmp_path: Path, monkeypatch) -> None:
    workspace = _repo(monkeypatch, tmp_path)
    from mloop.config import load_run_defaults

    defaults = load_run_defaults(workspace / ".mloop")
    assert (defaults.budget_rounds, defaults.budget_tokens) == (8, 200000)
    assert (defaults.step_timeout_seconds, defaults.crash_circuit, defaults.unscored_circuit) == (600, 3, 3)
# ---------------------------------------------------------------- AC-M4-10: report_only -> done CLI edge


def test_ac_m4_10_goal_done_closes_report_only(tmp_path: Path, monkeypatch) -> None:
    workspace = _repo(monkeypatch, tmp_path)
    eval_id = _frozen_eval(monkeypatch, workspace, tmp_path)
    _run(monkeypatch, ["goal", "new", "--title", "to-close", "--eval", eval_id, "--budget-rounds", "5"], cwd=workspace, expect=0)
    goal_id = json.loads(_capture_json(monkeypatch, ["--json", "goal", "list"], workspace))["goals"][0]["goal_id"]
    responses = [text_response(f"iter {i}") for i in range(8)]
    monkeypatch.setattr(cli, "_build_model_client", lambda: FakeModelClient(responses=list(responses)))
    # budget warn (4/5 = 80%) parks the goal in report_only for human review
    _run(monkeypatch, ["run", "--goal", goal_id, "--variant", "cand", "--patience", "99"], cwd=workspace, expect=0)
    store = Store(workspace / ".mloop" / "mloop.db")
    status_mid = store.get_goal(goal_id)["status"]
    store.close()
    assert status_mid == "report_only"  # budget exhaustion parked the goal for human review
    _run(monkeypatch, ["goal", "done", goal_id], cwd=workspace, expect=0)
    store = Store(workspace / ".mloop" / "mloop.db")
    row = store.get_goal(goal_id)
    audit = read_audit(workspace / ".mloop")
    store.close()
    assert row is not None and row["status"] == "done"
    assert any(entry.get("action") == "goal_done" and entry.get("goal_id") == goal_id for entry in audit)


def test_ac_m4_10_goal_done_refuses_non_report_only(tmp_path: Path, monkeypatch) -> None:
    workspace = _repo(monkeypatch, tmp_path)
    _run(monkeypatch, ["goal", "new", "--title", "drafty"], cwd=workspace, expect=0)
    goal_id = json.loads(_capture_json(monkeypatch, ["--json", "goal", "list"], workspace))["goals"][0]["goal_id"]
    code = _run(monkeypatch, ["goal", "done", goal_id], cwd=workspace)
    assert code == 2  # draft is not a closeable state (UsageError)
    store = Store(workspace / ".mloop" / "mloop.db")
    row = store.get_goal(goal_id)
    store.close()
    assert row is not None and row["status"] == "draft"
