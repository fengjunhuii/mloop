"""Approval queue: typed preview + three-way decision (F2.4, TASK-5/6).

Dangerous actions that did NOT hit the hard denylist land here (X6b). A
decision is one of approved (allow once: the previewed write is applied at the
next run's gate phase and the row becomes history) / denied / always_deny
(that action is mechanically refused for this goal henceforth). Consumption of
an approved preview is recorded in ``audit.jsonl`` so the schema stays at the
spec 5.2 field set.
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Protocol

from mloop.errors import MLoopError
from mloop.safety import SafetyPolicy, enforce_write
from mloop.storage import Store
from mloop.types import new_uuid_v7

APPROVAL_ACTIONS = ("write_file", "close_issue", "merge_pr")


class Journal(Protocol):
    """The slice of the run journal that approval replay needs."""

    def record(self, path: Path) -> None: ...


class ApprovalError(MLoopError):
    """Approval-queue policy violation (always-deny hit, unknown action...)."""


class ApprovalPending(MLoopError):
    """A write was queued for human approval instead of executing (X6b)."""


def _audit_file(mloop_dir: Path) -> Path:
    return Path(mloop_dir) / "audit.jsonl"


def write_audit(mloop_dir: Path, entry: dict) -> None:
    entry.setdefault("ts", time.time())
    with _audit_file(mloop_dir).open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(entry, ensure_ascii=False) + "\n")


def read_audit(mloop_dir: Path) -> list[dict]:
    audit_file = _audit_file(mloop_dir)
    if not audit_file.is_file():
        return []
    rows: list[dict] = []
    with audit_file.open("r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def _applied_ids(mloop_dir: Path) -> set[str]:
    return {
        row["approval_id"]
        for row in read_audit(mloop_dir)
        if row.get("action") == "approval_applied" and row.get("approval_id")
    }


def approval_todo_id(approval_id: str) -> str:
    """Deterministic todo id so the approve-kind todo stays 1:1 (spec 5.2)."""
    return f"todo-{approval_id}"


def request_approval(
    store: Store,
    mloop_dir: Path,
    goal_id: str,
    action: str,
    payload: dict,
    *,
    approval_id: str | None = None,
) -> dict:
    """Enqueue one typed-preview approval; always-deny hits refuse outright."""
    if action not in APPROVAL_ACTIONS:
        raise ApprovalError(f"unknown approval action: {action!r} (allowed: {APPROVAL_ACTIONS})")
    if store.has_always_deny(goal_id, action):
        raise ApprovalError(
            f"action {action!r} is always-denied for goal {goal_id}; request refused (X6b)"
        )
    approval_id = approval_id or new_uuid_v7()
    preview = json.dumps({"action": action, "goal_id": goal_id, "payload": payload}, ensure_ascii=False)
    store.insert_approval(goal_id, action, preview, approval_id)
    store.insert_todo(
        goal_id, "approve", f"approval {action} pending ({approval_id})", approval_todo_id(approval_id)
    )
    write_audit(mloop_dir, {"action": "approval_requested", "approval_id": approval_id, "goal_id": goal_id, "kind": action})
    row = store.get_approval(approval_id)
    assert row is not None
    return row


def decide(
    store: Store,
    mloop_dir: Path,
    approval_id: str,
    decision: str,
    decided_by: str = "human",
) -> dict:
    """Three-way decision on a pending row; re-deciding is refused."""
    if decision not in ("approved", "denied", "always_deny"):
        raise ApprovalError(f"invalid decision: {decision!r}")
    row = store.get_approval(approval_id)
    if row is None:
        raise ApprovalError(f"unknown approval: {approval_id}")
    if not store.decide_approval(approval_id, decision, decided_by):
        raise ApprovalError(f"approval {approval_id} already decided ({row['decision']!r})")
    todo = store.get_todo(approval_todo_id(approval_id))
    if todo is not None:
        store.update_todo_status(approval_todo_id(approval_id), "done" if decision == "approved" else "skipped")
    write_audit(mloop_dir, {"action": "approval_decided", "approval_id": approval_id, "decision": decision})
    updated = store.get_approval(approval_id)
    assert updated is not None
    return updated


def apply_approved(
    store: Store,
    mloop_dir: Path,
    goal_id: str,
    workspace: Path,
    *,
    safety: SafetyPolicy,
    journal: Journal,
) -> list[dict]:
    """Apply approved-but-not-yet-applied previews for this goal (allow once).

    The previewed write re-passes the workspace guard and the denylist before
    touching disk - approval never overrides X6a.
    """
    applied: list[dict] = []
    done_ids = _applied_ids(mloop_dir)
    for row in store.list_approvals(goal_id=goal_id):
        if row["decision"] != "approved" or row["approval_id"] in done_ids:
            continue
        preview = json.loads(row["preview_payload"])
        payload = preview.get("payload", {})
        if row["action"] == "write_file":
            target = enforce_write(safety, str(payload["path"]))
            resolved = (Path(workspace) / target).resolve()
            journal.record(resolved)
            resolved.parent.mkdir(parents=True, exist_ok=True)
            resolved.write_text(str(payload.get("content", "")), encoding="utf-8")
        else:
            raise ApprovalError(
                f"action {row['action']!r} has no M2 executor; approve only write_file previews"
            )
        write_audit(
            mloop_dir,
            {"action": "approval_applied", "approval_id": row["approval_id"], "goal_id": goal_id},
        )
        applied.append(row)
    return applied


__all__ = [
    "APPROVAL_ACTIONS",
    "ApprovalError",
    "ApprovalPending",
    "apply_approved",
    "approval_todo_id",
    "decide",
    "read_audit",
    "request_approval",
    "write_audit",
]
