"""TASK-5 B1-B4 (F2.4/X6a/X6b): typed preview queue, three-way decision, replay."""

import json
from pathlib import Path

import pytest

from mloop.approvals import (
    APPROVAL_ACTIONS,
    ApprovalError,
    apply_approved,
    decide,
    read_audit,
    request_approval,
)
from mloop.safety import load_safety
from mloop.storage import Store


class _Journal:
    """Minimal journal stand-in recording replayed writes."""

    def __init__(self) -> None:
        self.recorded: list[Path] = []

    def record(self, path: Path) -> None:
        self.recorded.append(path)


def _setup(tmp_path: Path) -> tuple[Store, Path, str]:
    from mloop.safety import SAFETY_FILE

    mloop_dir = tmp_path / ".mloop"
    mloop_dir.mkdir()
    (mloop_dir / SAFETY_FILE).write_text("denylist: []\nmax_files: 50\n", encoding="utf-8")
    store = Store(mloop_dir / "mloop.db")
    store.insert_goal({"goal_id": "g-a", "title": "approval goal", "eval_id": "demo"})
    return store, mloop_dir, "g-a"


def test_b1_request_enqueues_typed_preview(tmp_path: Path) -> None:
    store, mloop_dir, goal_id = _setup(tmp_path)
    row = request_approval(store, mloop_dir, goal_id, "write_file", {"path": "src/x.py", "content": "1"})
    preview = json.loads(row["preview_payload"])
    assert preview["action"] == "write_file"
    assert preview["goal_id"] == goal_id
    assert preview["payload"]["path"] == "src/x.py"
    assert row["decision"] is None
    assert store.pending_approval_count(goal_id) == 1
    store.close()


def test_b1_unknown_action_refused(tmp_path: Path) -> None:
    store, mloop_dir, goal_id = _setup(tmp_path)
    with pytest.raises(ApprovalError):
        request_approval(store, mloop_dir, goal_id, "drop_database", {})
    store.close()


def test_b2_three_way_decision(tmp_path: Path) -> None:
    store, mloop_dir, goal_id = _setup(tmp_path)
    a1 = request_approval(store, mloop_dir, goal_id, "write_file", {"path": "a.txt", "content": "1"})
    a2 = request_approval(store, mloop_dir, goal_id, "write_file", {"path": "b.txt", "content": "2"})
    a3 = request_approval(store, mloop_dir, goal_id, "write_file", {"path": "c.txt", "content": "3"})
    d1 = decide(store, mloop_dir, a1["approval_id"], "approved")
    d2 = decide(store, mloop_dir, a2["approval_id"], "denied")
    d3 = decide(store, mloop_dir, a3["approval_id"], "always_deny")
    assert (d1["decision"], d2["decision"], d3["decision"]) == ("approved", "denied", "always_deny")
    with pytest.raises(ApprovalError):  # re-deciding is refused
        decide(store, mloop_dir, a1["approval_id"], "denied")
    store.close()


def test_b3_always_deny_blocks_future_requests(tmp_path: Path) -> None:
    store, mloop_dir, goal_id = _setup(tmp_path)
    a1 = request_approval(store, mloop_dir, goal_id, "write_file", {"path": "a.txt", "content": "1"})
    decide(store, mloop_dir, a1["approval_id"], "always_deny")
    with pytest.raises(ApprovalError) as error:
        request_approval(store, mloop_dir, goal_id, "write_file", {"path": "b.txt", "content": "2"})
    assert "always-denied" in str(error.value)
    assert store.pending_approval_count(goal_id) == 0
    store.close()


def test_b4_approved_preview_applies_once_through_guard(tmp_path: Path) -> None:
    store, mloop_dir, goal_id = _setup(tmp_path)
    workspace = tmp_path / "ws"
    workspace.mkdir()
    (workspace / ".mloop").mkdir()
    row = request_approval(store, mloop_dir, goal_id, "write_file", {"path": "src/x.py", "content": "hello"})
    decide(store, mloop_dir, row["approval_id"], "approved")
    safety = load_safety(mloop_dir)
    journal = _Journal()
    applied = apply_approved(store, mloop_dir, goal_id, workspace, safety=safety, journal=journal)
    assert len(applied) == 1
    assert (workspace / "src" / "x.py").read_text(encoding="utf-8") == "hello"
    # allow-once: second application pass applies nothing
    again = apply_approved(store, mloop_dir, goal_id, workspace, safety=safety, journal=journal)
    assert again == []
    audit_actions = [row["action"] for row in read_audit(mloop_dir)]
    assert audit_actions.count("approval_applied") == 1
    store.close()


def test_b4_approved_replay_still_respects_denylist(tmp_path: Path) -> None:
    """Approval cannot smuggle a write that the hard denylist refuses (X6a wins)."""
    from mloop.safety import DenylistViolation, load_safety

    store, mloop_dir, goal_id = _setup(tmp_path)
    workspace = tmp_path / "ws"
    workspace.mkdir()
    (workspace / ".mloop").mkdir()
    (mloop_dir / "safety.yaml").write_text("denylist:\n  - .env\nmax_files: 50\n", encoding="utf-8")
    row = request_approval(store, mloop_dir, goal_id, "write_file", {"path": ".env", "content": "K=1"})
    decide(store, mloop_dir, row["approval_id"], "approved")
    safety = load_safety(mloop_dir)
    with pytest.raises(DenylistViolation):
        apply_approved(store, mloop_dir, goal_id, workspace, safety=safety, journal=_Journal())
    assert not (workspace / ".env").exists()
    store.close()


def test_b4_denylist_hit_is_pre_approval(tmp_path: Path) -> None:
    """AC-M2-6: the denylist gate fires before any approval row exists."""
    from mloop.safety import DenylistViolation, load_safety

    store, mloop_dir, goal_id = _setup(tmp_path)
    (mloop_dir / "safety.yaml").write_text("denylist:\n  - secrets/**\nmax_files: 50\n", encoding="utf-8")
    safety = load_safety(mloop_dir)
    with pytest.raises(DenylistViolation):
        # the tool layer calls enforce_write BEFORE request_approval; simulate that order
        from mloop.safety import enforce_write

        enforce_write(safety, "secrets/cred.txt")
    assert store.pending_approval_count(goal_id) == 0
    assert APPROVAL_ACTIONS == ("write_file", "close_issue", "merge_pr")
    store.close()


# ---------------------------------------------------------------- F-13: approve todo 1:1 (spec 5.2)


def test_f13_request_creates_approve_todo(tmp_path: Path) -> None:
    store, mloop_dir, goal_id = _setup(tmp_path)
    row = request_approval(store, mloop_dir, goal_id, "write_file", {"path": "a.txt", "content": "1"})
    todo = store.get_todo(f"todo-{row['approval_id']}")
    assert todo is not None
    assert todo["kind"] == "approve"
    assert todo["status"] == "open"
    assert todo["goal_id"] == goal_id
    store.close()


def test_f13_decide_settles_todo(tmp_path: Path) -> None:
    store, mloop_dir, goal_id = _setup(tmp_path)
    a1 = request_approval(store, mloop_dir, goal_id, "write_file", {"path": "a.txt", "content": "1"})
    a2 = request_approval(store, mloop_dir, goal_id, "write_file", {"path": "b.txt", "content": "2"})
    decide(store, mloop_dir, a1["approval_id"], "approved")
    decide(store, mloop_dir, a2["approval_id"], "denied")
    assert store.get_todo(f"todo-{a1['approval_id']}")["status"] == "done"
    assert store.get_todo(f"todo-{a2['approval_id']}")["status"] == "skipped"
    store.close()


def test_generated_approval_id_is_uuid_v7(tmp_path: Path) -> None:
    """AC-M4-7 B1: generated approval ids are UUIDv7 (spec 5.2; legacy
    'apr-...' rows stay readable, only new rows change shape)."""
    import uuid as uuid_module

    store, mloop_dir, goal_id = _setup(tmp_path)
    try:
        row = request_approval(store, mloop_dir, goal_id, "write_file", {"path": "src/x.py", "content": "1"})
        parsed = uuid_module.UUID(row["approval_id"])
        assert parsed.version == 7, f"approval id must be UUIDv7, got {row['approval_id']!r}"
    finally:
        store.close()
