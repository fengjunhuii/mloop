"""TASK-11 (AC-M2-9): doctor score 0-100 + top-3 actions + exit tiers 0/1/2."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "fixtures"))
sys.path.insert(0, str(Path(__file__).parent))

from helpers_evals import make_eval_dir
from mloop import cli
from mloop.approvals import request_approval
from mloop.doctor import doctor_payload
from mloop.storage import Store


def _run_in(cwd: Path, argv: list[str], monkeypatch, expect: int | None = None):
    monkeypatch.chdir(cwd)
    code = cli.main(argv)
    if expect is not None:
        assert code == expect
    return code


def _healthy_workspace(monkeypatch, tmp_path: Path) -> Path:
    """AC-M1-6 style example repo: init -> eval -> check -> freeze -> goal new."""
    workspace = tmp_path / "demo-repo"
    workspace.mkdir()
    (workspace / "calculator.py").write_text("def add(a, b):\n    raise NotImplementedError\n", encoding="utf-8")
    source = make_eval_dir(tmp_path / "evalsrc")
    _run_in(workspace, ["init"], monkeypatch, 0)
    _run_in(workspace, ["eval", "new", "demo-fix", "--tasks-dir", str(source)], monkeypatch, 0)
    _run_in(workspace, ["eval", "check", "demo-fix"], monkeypatch, 0)
    _run_in(workspace, ["eval", "freeze", "demo-fix", "--yes"], monkeypatch, 0)
    _run_in(workspace, ["goal", "new", "--title", "healthy", "--eval", "demo-fix"], monkeypatch, 0)
    return workspace


def test_b4_healthy_example_repo_scores_full(tmp_path: Path, monkeypatch) -> None:
    workspace = _healthy_workspace(monkeypatch, tmp_path)
    payload, exit_code = doctor_payload(workspace)
    assert exit_code == 0
    assert payload["score"] == 100
    assert payload["findings"] == []
    assert payload["top_actions"] == []


def test_b4_warning_tier_pending_approval(tmp_path: Path, monkeypatch) -> None:
    workspace = _healthy_workspace(monkeypatch, tmp_path)
    store = Store(workspace / ".mloop" / "mloop.db")
    goal_id = store.list_goals()[0]["goal_id"]
    request_approval(store, workspace / ".mloop", goal_id, "write_file", {"path": "x"})
    store.close()
    payload, exit_code = doctor_payload(workspace)
    assert exit_code == 1
    assert 0 <= payload["score"] < 100
    actions = payload["top_actions"]
    assert actions and "approve" in actions[0]


def test_b4_warning_tier_invalid_eval(tmp_path: Path, monkeypatch) -> None:
    workspace = _healthy_workspace(monkeypatch, tmp_path)
    store = Store(workspace / ".mloop" / "mloop.db")
    store.upsert_eval("demo-fix", "tests", 5, validity="invalid")
    store.close()
    payload, exit_code = doctor_payload(workspace)
    assert exit_code == 1
    assert any(f["name"] == "eval:demo-fix" for f in payload["findings"])
    assert payload["top_actions"]  # repair action named


def test_b4_blocking_tier_missing_workspace(tmp_path: Path) -> None:
    payload, exit_code = doctor_payload(tmp_path / "nowhere")
    assert exit_code == 2
    assert payload["score"] == 0
    assert "init" in payload["top_actions"][0]


def test_b4_blocking_tier_corrupt_db(tmp_path: Path) -> None:

    workspace = tmp_path / "broken"
    (workspace / ".mloop").mkdir(parents=True)
    (workspace / ".mloop" / "mloop.db").write_bytes(b"not a database at all")
    payload, exit_code = doctor_payload(workspace)
    assert exit_code == 2
    assert payload["score"] == 0


def test_b4_top3_capped_at_three(tmp_path: Path, monkeypatch) -> None:
    workspace = _healthy_workspace(monkeypatch, tmp_path)
    store = Store(workspace / ".mloop" / "mloop.db")
    goal_id = store.list_goals()[0]["goal_id"]
    request_approval(store, workspace / ".mloop", goal_id, "write_file", {"path": "a"})
    request_approval(store, workspace / ".mloop", goal_id, "write_file", {"path": "b"})
    store.set_global_flag("kill_flag", "1")
    (workspace / ".mloop" / "safety.yaml").unlink()
    store.close()
    payload, exit_code = doctor_payload(workspace)
    assert exit_code == 1
    assert len(payload["top_actions"]) == 3
    deductions = sorted((f["deduction"] for f in payload["findings"]), reverse=True)
    assert payload["score"] == max(0, 100 - sum(deductions))
