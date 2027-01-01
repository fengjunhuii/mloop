"""TASK-12 B1-B6: CLI six commands, exit-code contract, --json parity."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "fixtures"))
sys.path.insert(0, str(Path(__file__).parent))

from fake_provider import FakeModelClient

from helpers_evals import GOOD_SOLUTION
from mloop import cli
from mloop.errors import ModelCallError
from mloop.llm.types import LLMResponse, StopReason
from mloop.messages import TextPart, ToolCallPart
from mloop.types import TokenUsage


def _run(monkeypatch, argv: list[str], cwd: Path | None = None, expect: int | None = None):
    if cwd is not None:
        monkeypatch.chdir(cwd)
    code = cli.main(argv)
    if expect is not None:
        assert code == expect, f"exit {code} != {expect} for {argv}"
    return code


def _make_demo_workspace(tmp_path: Path) -> Path:
    """A minimal eval source dir + workspace the CLI can act on."""
    import shutil

    from helpers_evals import make_eval_dir

    workspace = tmp_path / "repo"
    workspace.mkdir()
    (workspace / "calculator.py").write_text("def add(a, b):\n    raise NotImplementedError\n", encoding="utf-8")
    # build a source eval with helpers, then reuse its tree as --tasks-dir content
    source = make_eval_dir(tmp_path / "evalsrc")
    shutil.copy2(source / "eval.json", tmp_path / "decl.json")
    return workspace


def _setup_repo(monkeypatch, tmp_path: Path) -> Path:
    workspace = _make_demo_workspace(tmp_path)
    _run(monkeypatch, ["init"], cwd=workspace, expect=0)
    return workspace


def _tool_call_response() -> LLMResponse:
    return LLMResponse(
        parts=(ToolCallPart(id="c1", name="write_file", arguments={
            "path": "calculator.py",
            "content": GOOD_SOLUTION,
        }),),
        stop_reason=StopReason.TOOL_USE,
        usage=TokenUsage(input_tokens=10, output_tokens=5),
    )


def _text(text: str) -> LLMResponse:
    return LLMResponse(
        parts=(TextPart(text),),
        stop_reason=StopReason.END_TURN,
        usage=TokenUsage(input_tokens=3, output_tokens=2),
    )


def _fake(responses):
    return FakeModelClient(responses=list(responses))


def test_b2_init_creates_skeleton_and_refuses_duplicate(tmp_path, monkeypatch) -> None:
    workspace = _setup_repo(monkeypatch, tmp_path)
    assert (workspace / ".mloop" / "mloop.db").is_file()
    assert (workspace / ".mloop" / "mloop.toml").is_file()
    assert (workspace / ".mloop" / "safety.yaml").is_file()
    code = _run(monkeypatch, ["init"], cwd=workspace)
    assert code == 2  # existing .mloop refuses


def test_b2_init_json_flag_parses(tmp_path, monkeypatch) -> None:
    workspace = _make_demo_workspace(tmp_path)
    import io
    from contextlib import redirect_stdout

    monkeypatch.chdir(workspace)
    buffer = io.StringIO()
    with redirect_stdout(buffer):
        code = cli.main(["--json", "init"])
    assert code == 0
    payload = json.loads(buffer.getvalue())
    assert payload["initialized"] is True


def test_b3_eval_new_check_freeze_repair_chain(tmp_path, monkeypatch) -> None:
    workspace = _setup_repo(monkeypatch, tmp_path)
    source = tmp_path / "evalsrc" / "evals" / "demo-fix"
    _run(monkeypatch, ["eval", "new", "demo-fix", "--tasks-dir", str(source)], cwd=workspace, expect=0)
    _run(monkeypatch, ["eval", "check", "demo-fix"], cwd=workspace, expect=0)  # all checks pass -> valid
    _run(monkeypatch, ["eval", "freeze", "demo-fix", "--yes"], cwd=workspace, expect=0)
    # non-interactive freeze without --yes is refused (double-confirm policy)
    _run(monkeypatch, ["eval", "freeze", "demo-fix", "--yes"], cwd=workspace, expect=2)  # frozen -> not valid anymore
    # tamper -> check reports invalid (exit 1) -> repair restores
    task_file = workspace / ".mloop" / "evals" / "demo-fix" / "tasks" / "task-001.json"
    task_file.write_text(task_file.read_text(encoding="utf-8") + " ", encoding="utf-8")
    _run(monkeypatch, ["eval", "check", "demo-fix"], cwd=workspace, expect=1)
    _run(monkeypatch, ["eval", "repair", "demo-fix", "--reason", "restored from template"], cwd=workspace, expect=0)
    _run(monkeypatch, ["eval", "repair", "demo-fix", "--reason", "again"], cwd=workspace, expect=2)  # only invalid repairs


def test_b3_eval_freeze_non_interactive_requires_yes(tmp_path, monkeypatch) -> None:
    workspace = _setup_repo(monkeypatch, tmp_path)
    source = tmp_path / "evalsrc" / "evals" / "demo-fix"
    _run(monkeypatch, ["eval", "new", "demo-fix", "--tasks-dir", str(source)], cwd=workspace, expect=0)
    _run(monkeypatch, ["eval", "check", "demo-fix"], cwd=workspace, expect=0)
    _run(monkeypatch, ["eval", "freeze", "demo-fix"], cwd=workspace, expect=2)  # no --yes in non-TTY


def test_b4_goal_lifecycle(tmp_path, monkeypatch) -> None:
    workspace = _setup_repo(monkeypatch, tmp_path)
    source = tmp_path / "evalsrc" / "evals" / "demo-fix"
    _run(monkeypatch, ["eval", "new", "demo-fix", "--tasks-dir", str(source)], cwd=workspace, expect=0)
    import io
    from contextlib import redirect_stdout

    monkeypatch.chdir(workspace)
    buffer = io.StringIO()
    with redirect_stdout(buffer):
        cli.main(["--json", "goal", "new", "--title", "demo goal", "--eval", "demo-fix"])
    created = json.loads(buffer.getvalue())
    goal_id = created["goal_id"]
    _run(monkeypatch, ["goal", "list"], cwd=workspace, expect=0)
    _run(monkeypatch, ["goal", "show", goal_id], cwd=workspace, expect=0)
    _run(monkeypatch, ["goal", "pause", goal_id], cwd=workspace, expect=0)
    _run(monkeypatch, ["goal", "resume", goal_id], cwd=workspace, expect=0)
    _run(monkeypatch, ["goal", "lease", goal_id], cwd=workspace, expect=2)  # F-06: bare lease refuses (spec 5.3 wants --force)
    _run(monkeypatch, ["goal", "lease", goal_id, "--force"], cwd=workspace, expect=0)
    _run(monkeypatch, ["goal", "delete", goal_id], cwd=workspace, expect=2)  # needs --yes
    _run(monkeypatch, ["goal", "delete", goal_id, "--yes"], cwd=workspace, expect=0)
    _run(monkeypatch, ["goal", "show", goal_id], cwd=workspace, expect=2)  # unknown -> usage error
    _run(monkeypatch, ["goal", "show", "missing-goal"], cwd=workspace, expect=2)


def test_audit_rows_for_goal_delete_and_eval_freeze(tmp_path, monkeypatch) -> None:
    # AC-M4-4 (AC-G-3 clearance): D-7's audited-action families were missing
    # goal_delete and eval_freeze - both must land in audit.jsonl, readable
    # back with their identifiers (goal_id / eval_id + freeze_digest).
    import io
    from contextlib import redirect_stdout

    from mloop.approvals import read_audit

    workspace = _setup_repo(monkeypatch, tmp_path)
    source = tmp_path / "evalsrc" / "evals" / "demo-fix"
    _run(monkeypatch, ["eval", "new", "demo-fix", "--tasks-dir", str(source)], cwd=workspace, expect=0)
    _run(monkeypatch, ["eval", "check", "demo-fix"], cwd=workspace, expect=0)
    _run(monkeypatch, ["eval", "freeze", "demo-fix", "--yes"], cwd=workspace, expect=0)

    monkeypatch.chdir(workspace)
    buffer = io.StringIO()
    with redirect_stdout(buffer):
        cli.main(["--json", "goal", "new", "--title", "audit demo", "--eval", "demo-fix"])
    goal_id = json.loads(buffer.getvalue())["goal_id"]
    _run(monkeypatch, ["goal", "delete", goal_id, "--yes"], cwd=workspace, expect=0)

    rows = read_audit(workspace / ".mloop")
    freeze_rows = [r for r in rows if r.get("action") == "eval_freeze"]
    delete_rows = [r for r in rows if r.get("action") == "goal_delete"]
    assert freeze_rows, "eval freeze must write an audit row"
    assert freeze_rows[0]["eval_id"] == "demo-fix"
    assert freeze_rows[0]["freeze_digest"]
    assert "ts" in freeze_rows[0]
    assert delete_rows, "goal delete must write an audit row"
    assert delete_rows[0]["goal_id"] == goal_id
    assert "ts" in delete_rows[0]


def test_b6_run_requires_config_when_not_dry(tmp_path, monkeypatch) -> None:
    workspace = _setup_repo(monkeypatch, tmp_path)
    source = tmp_path / "evalsrc" / "evals" / "demo-fix"
    _run(monkeypatch, ["eval", "new", "demo-fix", "--tasks-dir", str(source)], cwd=workspace, expect=0)
    import io
    from contextlib import redirect_stdout

    monkeypatch.chdir(workspace)
    buffer = io.StringIO()
    with redirect_stdout(buffer):
        cli.main(["--json", "goal", "new", "--title", "g", "--eval", "demo-fix"])
    goal_id = json.loads(buffer.getvalue())["goal_id"]
    # unbound eval -> usage error
    monkeypatch.chdir(workspace)
    buffer = io.StringIO()
    with redirect_stdout(buffer):
        cli.main(["--json", "goal", "new", "--title", "no eval"])
    plain_goal = json.loads(buffer.getvalue())["goal_id"]
    _run(monkeypatch, ["run", "--goal", plain_goal], cwd=workspace, expect=2)

    # dry termination runs zero iterations without any model config
    _run(monkeypatch, ["run", "--goal", goal_id, "--termination", "dry"], cwd=workspace, expect=0)

    # real termination without model config -> exit 2 with clear error
    _run(monkeypatch, ["run", "--goal", goal_id], cwd=workspace, expect=2)


def test_b4_run_full_cycle_fake_provider(tmp_path, monkeypatch) -> None:
    workspace = _setup_repo(monkeypatch, tmp_path)
    source = tmp_path / "evalsrc" / "evals" / "demo-fix"
    _run(monkeypatch, ["eval", "new", "demo-fix", "--tasks-dir", str(source)], cwd=workspace, expect=0)
    _run(monkeypatch, ["eval", "check", "demo-fix"], cwd=workspace, expect=0)
    _run(monkeypatch, ["eval", "freeze", "demo-fix", "--yes"], cwd=workspace, expect=0)

    import io
    from contextlib import redirect_stdout

    monkeypatch.chdir(workspace)
    buffer = io.StringIO()
    with redirect_stdout(buffer):
        cli.main(["--json", "goal", "new", "--title", "run goal", "--eval", "demo-fix", "--budget-rounds", "3"])
    goal_id = json.loads(buffer.getvalue())["goal_id"]
    # baseline variant: model does nothing, scores stay at zero
    monkeypatch.setattr(cli, "_build_model_client", lambda: _fake([_text("nothing to do")] * 6))
    _run(monkeypatch, ["run", "--goal", goal_id, "--variant", "baseline", "--patience", "2"], cwd=workspace, expect=0)

    # candidate variant: first iteration writes the fix, later ones plateau
    monkeypatch.setattr(
        cli,
        "_build_model_client",
        lambda: _fake([_tool_call_response(), _text("fix applied"), _text("hold"), _text("hold"), _text("hold")]),
    )
    _run(monkeypatch, ["run", "--goal", goal_id, "--variant", "candidate", "--patience", "2"], cwd=workspace, expect=0)

    # compare produces Wilson report; --json payload parseable
    monkeypatch.chdir(workspace)
    buffer = io.StringIO()
    with redirect_stdout(buffer):
        code = cli.main(["--json", "compare", f"goal:{goal_id}", "baseline", "candidate"])
    assert code == 0
    payload = json.loads(buffer.getvalue())
    assert payload["variant_a"]["variant"] == "baseline"
    assert payload["variant_b"]["completed"] == 5
    assert len(payload["variant_a"]["ci"]) == 2
    assert payload["drift"], "all five tasks must flip between the variants"
    report_file = Path(payload["report_file"])
    assert report_file.is_file()

    # X5: tamper the frozen eval, compare must refuse with exit 2
    task_file = workspace / ".mloop" / "evals" / "demo-fix" / "tasks" / "task-002.json"
    task_file.write_text(task_file.read_text(encoding="utf-8") + " ", encoding="utf-8")
    _run(monkeypatch, ["compare", goal_id, "baseline", "candidate"], cwd=workspace, expect=2)


def test_b6_status_and_human_output(tmp_path, monkeypatch) -> None:
    workspace = _setup_repo(monkeypatch, tmp_path)
    _run(monkeypatch, ["status"], cwd=workspace, expect=0)
    import io
    from contextlib import redirect_stdout

    monkeypatch.chdir(workspace)
    buffer = io.StringIO()
    with redirect_stdout(buffer):
        code = cli.main(["--json", "status"])
    assert code == 0
    payload = json.loads(buffer.getvalue())
    assert payload["goals"] == []

def test_b5_compare_unknown_goal_exit_2(tmp_path, monkeypatch) -> None:
    workspace = _setup_repo(monkeypatch, tmp_path)
    _run(monkeypatch, ["compare", "no-such-goal", "a", "b"], cwd=workspace, expect=2)


# ---------------------------------------------------------------- review-fix regressions


class _FailingClient:
    """complete() always raises ModelCallError: provider down after retries."""

    def complete(self, request):
        raise ModelCallError("provider unreachable after retries")

    def stream(self, request):
        raise ModelCallError("provider unreachable after retries")


def _goal_for_run(monkeypatch, tmp_path: Path, budget_rounds: int = 3) -> tuple[Path, str]:
    workspace = _setup_repo(monkeypatch, tmp_path)
    source = tmp_path / "evalsrc" / "evals" / "demo-fix"
    _run(monkeypatch, ["eval", "new", "demo-fix", "--tasks-dir", str(source)], cwd=workspace, expect=0)
    _run(monkeypatch, ["eval", "check", "demo-fix"], cwd=workspace, expect=0)
    _run(monkeypatch, ["eval", "freeze", "demo-fix", "--yes"], cwd=workspace, expect=0)
    import io
    from contextlib import redirect_stdout

    monkeypatch.chdir(workspace)
    buffer = io.StringIO()
    with redirect_stdout(buffer):
        cli.main(["--json", "goal", "new", "--title", "review fixes", "--eval", "demo-fix",
                  "--budget-rounds", str(budget_rounds)])
    goal_id = json.loads(buffer.getvalue())["goal_id"]
    return workspace, goal_id


def test_mloop_dir_is_protected_from_agent_writes(tmp_path, monkeypatch) -> None:
    workspace = _setup_repo(monkeypatch, tmp_path)
    eval_root = workspace / ".mloop" / "evals" / "demo-fix"
    journal = cli.FileJournal()
    from mloop.safety import SafetyPolicy, WriteBudget

    registry = cli._run_tool_registry(workspace, eval_root, journal, SafetyPolicy(), WriteBudget(), None)
    # relative path: the drive-absolute rejection must not mask the protected-root guard
    envelope = registry.dispatcher().dispatch("write_file", {
        "path": ".mloop/ledgers/g/ledger.jsonl",
        "content": '{"iter":0,"decision":"keep"}',
    })
    assert envelope["ok"] is False
    assert envelope["error_type"] == "GuardViolation"
    assert "protected" in envelope["error"]
    assert not (workspace / ".mloop" / "ledgers" / "g" / "ledger.jsonl").exists()


def test_run_records_crash_row_and_reverts_on_model_failure(tmp_path, monkeypatch) -> None:
    workspace, goal_id = _goal_for_run(monkeypatch, tmp_path)
    broken = (workspace / "calculator.py").read_text(encoding="utf-8")
    monkeypatch.setattr(cli, "_build_model_client", lambda: _FailingClient())
    import io
    from contextlib import redirect_stdout

    monkeypatch.chdir(workspace)
    buffer = io.StringIO()
    with redirect_stdout(buffer):
        code = cli.main(["--json", "run", "--goal", goal_id, "--variant", "baseline", "--patience", "2"])
    assert code == 2
    payload = json.loads(buffer.getvalue())
    assert payload["outcome"] == "crash"
    assert payload["iterations"] == 1
    assert payload["ledger"][0]["decision"] == "crash"
    assert (workspace / "calculator.py").read_text(encoding="utf-8") == broken


def test_run_refuses_rerun_of_scored_variant(tmp_path, monkeypatch) -> None:
    workspace, goal_id = _goal_for_run(monkeypatch, tmp_path)
    monkeypatch.setattr(cli, "_build_model_client", lambda: _fake([_text("nothing to do")] * 6))
    _run(monkeypatch, ["run", "--goal", goal_id, "--variant", "baseline", "--patience", "2"], cwd=workspace, expect=0)
    _run(monkeypatch, ["run", "--goal", goal_id, "--variant", "baseline", "--patience", "2"], cwd=workspace, expect=2)
    # M2: --resume is the supported way back in (was a refusal placeholder in M1);
    # the plateaued ledger stops immediately (patience), so this exits 0 with no new rows
    _run(monkeypatch, ["run", "--goal", goal_id, "--variant", "baseline", "--patience", "2", "--resume"], cwd=workspace, expect=0)


def test_run_budget_zero_produces_toolless_wrapup_summary(tmp_path, monkeypatch) -> None:
    workspace, goal_id = _goal_for_run(monkeypatch, tmp_path, budget_rounds=0)
    monkeypatch.setattr(cli, "_build_model_client", lambda: _fake([_text("wrapup: nothing tried")]))
    import io
    from contextlib import redirect_stdout

    monkeypatch.chdir(workspace)
    buffer = io.StringIO()
    with redirect_stdout(buffer):
        code = cli.main(["--json", "run", "--goal", goal_id, "--variant", "baseline", "--patience", "2"])
    assert code == 0
    payload = json.loads(buffer.getvalue())
    assert payload["outcome"] == "budget_exhausted"
    assert payload["iterations"] == 0
    assert payload["ledger"] == []
    assert payload["summary"] == "wrapup: nothing tried"


def test_eval_new_with_too_few_tasks_exits_2(tmp_path, monkeypatch) -> None:
    workspace = _setup_repo(monkeypatch, tmp_path)
    import json as json_module
    import shutil

    source = tmp_path / "tiny-eval"
    (source / "tasks").mkdir(parents=True)
    for task_id in ("task-001", "task-002", "task-003"):
        (source / "tasks" / f"{task_id}.json").write_text(json_module.dumps({"task_id": task_id}), encoding="utf-8")
    shutil.copy2(tmp_path / "evalsrc" / "evals" / "demo-fix" / "judge.py", source / "judge.py")
    _run(monkeypatch, ["eval", "new", "tiny", "--tasks-dir", str(source)], cwd=workspace, expect=2)


# ------------------------------------------------------------------ AC-M4-6: traversal rejection


def test_eval_new_traversal_id_exits_2_with_zero_residue(tmp_path, monkeypatch) -> None:
    """B4: the slug check fires before any copy - an invalid id leaves no
    half-built eval dir under .mloop/evals/."""
    import contextlib
    import io

    workspace = _setup_repo(monkeypatch, tmp_path)
    source = tmp_path / "evalsrc" / "evals" / "demo-fix"
    err = io.StringIO()
    with contextlib.redirect_stderr(err):
        _run(monkeypatch, ["eval", "new", "../evil", "--tasks-dir", str(source)], cwd=workspace, expect=2)
    assert "must match" in err.getvalue(), "rejection must come from the slug check"
    assert not any((workspace / ".mloop" / "evals").iterdir()), "invalid id left residue"


def test_eval_and_goal_commands_reject_traversal_ids(tmp_path, monkeypatch) -> None:
    """B3: check/freeze/repair/goal new slug-check before joining evals/<id>."""
    import contextlib
    import io

    workspace = _setup_repo(monkeypatch, tmp_path)
    for argv in (
        ["eval", "check", "../evil"],
        ["eval", "freeze", "../evil"],
        ["eval", "repair", "../evil", "--reason", "x"],
        ["goal", "new", "--title", "t", "--eval", "../evil"],
    ):
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            _run(monkeypatch, argv, cwd=workspace, expect=2)
        assert "must match" in err.getvalue(), f"expected slug rejection for {argv}, got: {err.getvalue()!r}"


def test_compare_traversal_variant_exits_2(tmp_path, monkeypatch) -> None:
    """B2: variant names become report filename parts - traversal refused."""
    import contextlib
    import io

    workspace = _setup_repo(monkeypatch, tmp_path)
    err = io.StringIO()
    with contextlib.redirect_stderr(err):
        _run(monkeypatch, ["compare", "some-goal", "../evil", "b"], cwd=workspace, expect=2)
    assert "guard violation" in err.getvalue(), f"expected guard rejection, got: {err.getvalue()!r}"


def test_trial_ids_are_uuid_v7(tmp_path, monkeypatch) -> None:
    """AC-M4-7 B1: new trial rows carry UUIDv7 ids (spec 5.2)."""
    import uuid as uuid_module

    from mloop.storage import Store

    workspace = _setup_repo(monkeypatch, tmp_path)
    source = tmp_path / "evalsrc" / "evals" / "demo-fix"
    _run(monkeypatch, ["eval", "new", "demo-fix", "--tasks-dir", str(source)], cwd=workspace, expect=0)
    _run(monkeypatch, ["eval", "check", "demo-fix"], cwd=workspace, expect=0)
    _run(monkeypatch, ["eval", "freeze", "demo-fix", "--yes"], cwd=workspace, expect=0)

    import io
    from contextlib import redirect_stdout

    monkeypatch.chdir(workspace)
    buffer = io.StringIO()
    with redirect_stdout(buffer):
        cli.main(["--json", "goal", "new", "--title", "v7 ids", "--eval", "demo-fix", "--budget-rounds", "2"])
    goal_id = json.loads(buffer.getvalue())["goal_id"]

    monkeypatch.setattr(cli, "_build_model_client", lambda: _fake([_text("nothing to do")] * 6))
    _run(monkeypatch, ["run", "--goal", goal_id, "--variant", "v7check", "--patience", "99"], cwd=workspace, expect=0)

    store = Store(workspace / ".mloop" / "mloop.db")
    try:
        trials = store.list_trials(eval_id="demo-fix", variant="v7check")
        assert trials, "run must have recorded trials"
        for trial in trials:
            assert uuid_module.UUID(trial.trial_id).version == 7, f"trial id not v7: {trial.trial_id}"
    finally:
        store.close()
