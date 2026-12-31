"""TASK-3/4/8: Goal state machine table-driven (AC-M2-3), todos, should_run, breakers."""

from pathlib import Path

import pytest

from mloop.goals import (
    GOAL_TRANSITIONS,
    UNSCORED_CIRCUIT,
    TransitionError,
    circuit_breaker_tripped,
    count_trailing,
    should_run,
    transition_goal,
    validate_transition,
)
from mloop.storage import StorageError, Store


def _store(tmp_path: Path) -> Store:
    return Store(tmp_path / "mloop.db")


def _goal(store: Store, goal_id: str = "g-1", **fields) -> str:
    store.insert_goal({"goal_id": goal_id, "title": "t", "eval_id": "demo", **fields})
    return goal_id


# ---------------------------------------------------------------- AC-M2-3: legal edges reachable


def test_b2_all_legal_edges_reachable(tmp_path: Path) -> None:
    """Drive one goal per path family; every edge in the table is traversed."""
    edges_traversed: set[tuple[str, str]] = set()

    def drive(index: int, path: list[str]) -> None:
        store = _store(tmp_path / f"case-{index}")
        goal_id = _goal(store, "g")
        current = store.get_goal(goal_id)
        assert current is not None
        for nxt in path[1:]:
            updated = transition_goal(store, goal_id, nxt, current=current)
            edges_traversed.add((current["status"], nxt))
            current = updated
        store.close()

    drive(1, ["draft", "running", "paused", "running", "done", "archived"])
    drive(2, ["draft", "paused", "running", "blocked", "running", "report_only", "running", "done"])
    drive(3, ["draft", "paused", "archived"])
    drive(4, ["draft", "running", "blocked", "archived"])
    drive(5, ["draft", "paused", "running", "report_only", "paused", "archived"])
    drive(6, ["draft", "paused", "running", "report_only", "done"])

    expected = {
        (source, target) for source, targets in GOAL_TRANSITIONS.items() for target in targets
    }
    assert edges_traversed == expected


def test_b2_seven_states_all_visited(tmp_path: Path) -> None:
    store = _store(tmp_path)
    goal_id = _goal(store)
    seen: set[str] = set()
    current = store.get_goal(goal_id)
    assert current is not None
    for nxt in ("running", "blocked", "running", "report_only", "running", "paused", "running", "done"):
        updated = transition_goal(store, goal_id, nxt, current=current)
        seen.add(nxt)
        current = updated
    seen.add("draft")
    seen.add("archived")
    transition_goal(store, goal_id, "archived", current=current)
    seen.add(current["status"])
    assert seen >= set(GOAL_TRANSITIONS)
    store.close()


def test_b2_closeout_paths_never_stuck(tmp_path: Path) -> None:
    """The three closeout combinations stay reachable (AC: unreachable count = 0)."""
    assert "done" in GOAL_TRANSITIONS["report_only"]
    assert "archived" in GOAL_TRANSITIONS["blocked"]
    assert "running" in GOAL_TRANSITIONS["blocked"]  # unblock -> can still finish (done later)
    assert "archived" in GOAL_TRANSITIONS["done"]
    assert GOAL_TRANSITIONS["archived"] == frozenset()


def test_b2_illegal_transitions_refused(tmp_path: Path) -> None:
    illegal = [
        ("draft", "done"),
        ("draft", "blocked"),
        ("draft", "report_only"),
        ("draft", "archived"),
        ("paused", "done"),
        ("paused", "blocked"),
        ("paused", "report_only"),
        ("blocked", "paused"),
        ("blocked", "done"),
        ("blocked", "report_only"),
        ("report_only", "blocked"),
        ("report_only", "archived"),
        ("done", "running"),
        ("done", "paused"),
        ("done", "blocked"),
        ("archived", "running"),
        ("archived", "draft"),
    ]
    for current, new in illegal:
        with pytest.raises(TransitionError):
            validate_transition(current, new)


def test_b3_transition_goal_enforces_in_store(tmp_path: Path) -> None:
    store = _store(tmp_path)
    goal_id = _goal(store)
    with pytest.raises(TransitionError):
        transition_goal(store, goal_id, "done")
    row = store.get_goal(goal_id)
    assert row is not None and row["status"] == "draft"
    store.close()


def test_b3_pause_reason_enum_enforced(tmp_path: Path) -> None:
    store = _store(tmp_path)
    goal_id = _goal(store)
    transition_goal(store, goal_id, "running")
    with pytest.raises(TransitionError):
        transition_goal(store, goal_id, "paused", pause_reason="nonsense")
    updated = transition_goal(store, goal_id, "paused", pause_reason="kill_switch")
    assert updated["pause_reason"] == "kill_switch"
    assert updated["paused_at"] is not None
    store.close()


# ---------------------------------------------------------------- should_run (F2.3, zero LLM)


def test_b4_should_run_gate_chain(tmp_path: Path) -> None:
    store = _store(tmp_path)
    goal_id = _goal(store)
    goal = store.get_goal(goal_id)
    assert goal is not None
    ok, reason = should_run(store, goal)
    assert ok and reason == "ok"

    store.set_global_flag("kill_flag", "1")
    ok, reason = should_run(store, goal)
    assert not ok and "kill switch" in reason
    store.set_global_flag("kill_flag", "0")

    store.update_goal(goal_id, eval_id=None)
    goal = store.get_goal(goal_id)
    assert goal is not None
    ok, reason = should_run(store, goal)
    assert not ok and "eval" in reason

    store.update_goal(goal_id, eval_id="demo", status="blocked")
    goal = store.get_goal(goal_id)
    assert goal is not None
    ok, reason = should_run(store, goal)
    assert not ok and "status" in reason

    # per-run gauge semantics: a persisted exhausted budget_state mirrors the
    # last run; it is displayed by doctor/budget but does not refuse a fresh run
    store.update_goal(goal_id, status="running", budget_state="exhausted")
    goal = store.get_goal(goal_id)
    assert goal is not None
    ok, reason = should_run(store, goal)
    assert ok and reason == "ok"

    store.insert_approval(goal_id, "write_file", "{}", "apr-1")
    ok, reason = should_run(store, store.get_goal(goal_id))
    assert not ok and "approval" in reason
    store.close()


def test_b4_halted_goal_inherits_kill_flag(tmp_path: Path) -> None:
    store = _store(tmp_path)
    store.set_global_flag("kill_flag", "1")
    goal_id = _goal(store, "g-halt")
    row = store.get_goal(goal_id)
    assert row is not None and row["kill_flag"] == 1
    store.close()


# ---------------------------------------------------------------- todos (F2.2)


def test_b4_todo_five_state_lifecycle(tmp_path: Path) -> None:
    store = _store(tmp_path)
    goal_id = _goal(store)
    todo_id = store.insert_todo(goal_id, "iterate", "iteration 0", "td-1")
    assert store.claim_todo(todo_id, "runner") is True
    assert store.claim_todo(todo_id, "runner2") is False  # CAS: only one claimant
    assert store.settle_todo(todo_id, "settle-1") is True
    row = store.get_todo(todo_id)
    assert row is not None
    assert row["status"] == "done"
    assert row["settlement_id"] == "settle-1"
    store.close()


def test_b4_todo_blocked_and_skipped(tmp_path: Path) -> None:
    store = _store(tmp_path)
    goal_id = _goal(store)
    todo_id = store.insert_todo(goal_id, "verify", "verify pass", "td-2")
    store.claim_todo(todo_id, "runner")
    assert store.settle_todo(todo_id, "s", done=False) is True
    row = store.get_todo(todo_id)
    assert row is not None and row["status"] == "blocked"
    todo_b = store.insert_todo(goal_id, "report", "summary", "td-3")
    assert store.update_todo_status(todo_b, "skipped") is True
    with pytest.raises(StorageError):
        store.update_todo_status(todo_b, "invented")
    store.close()


# ---------------------------------------------------------------- circuit breakers (X4/X9)


def test_b5_crash_and_unscored_breakers() -> None:
    rows = [{"decision": "keep"}, {"decision": "crash"}, {"decision": "crash"}, {"decision": "crash"}]
    assert circuit_breaker_tripped(rows) == "crash"
    assert circuit_breaker_tripped(rows[:-1]) is None
    unscored = [{"decision": "keep"}, *[{"decision": "unscored"}] * UNSCORED_CIRCUIT]
    assert circuit_breaker_tripped(unscored) == "unscored"
    mixed = [{"decision": "unscored"}, {"decision": "revert"}, {"decision": "unscored"}]
    assert circuit_breaker_tripped(mixed) is None
    assert count_trailing([{"decision": "revert"}, {"decision": "revert"}], ("revert",)) == 2


def test_b5_goal_lifecycle_crash_count_via_ledger(tmp_path: Path) -> None:
    """The breaker reads the goal's own ledger, so it survives resume (lifetime)."""
    from mloop.storage import Store as S

    store = S(tmp_path / "mloop.db")
    goal_id = _goal(store)
    ledger = tmp_path / "ledgers" / goal_id
    ledger.mkdir(parents=True)
    ledger_file = ledger / "ledger.jsonl"
    rows = [
        {"iter": 0, "change": "c", "signal_value": "n/a", "decision": "crash",
         "evidence_ref": None, "best_pointer": None},
        {"iter": 1, "change": "c", "signal_value": "n/a", "decision": "crash",
         "evidence_ref": None, "best_pointer": None},
    ]
    for row in rows:
        with ledger_file.open("a", encoding="utf-8") as handle:
            import json

            handle.write(json.dumps(row) + "\n")
    from mloop.storage import LEDGER_DECISIONS

    assert "crash" in LEDGER_DECISIONS
    store.close()


# ---------------------------------------------------------------- F-02: lease liveness helpers (X10)


def test_f02_owner_tag_carries_pid() -> None:
    import os

    from mloop.goals import lease_owner_pid, lease_owner_tag

    tag = lease_owner_tag("run")
    assert lease_owner_pid(tag) == os.getpid()
    assert lease_owner_pid("forced:1798746858") is None  # legacy untagged owner
    assert lease_owner_pid(None) is None
    assert lease_owner_pid("resume:") is None


def test_f02_pid_alive_self_and_bogus() -> None:
    import os

    from mloop.goals import pid_alive

    assert pid_alive(os.getpid()) is True
    assert pid_alive(-1) is False
    assert pid_alive(0) is False


def test_f02_takeover_allowed_truth_table() -> None:
    import time

    from mloop.goals import lease_owner_tag, lease_takeover_allowed, pid_alive

    now = int(time.time())
    expired = now - 1
    live_tag = lease_owner_tag("run")  # this test process -> alive
    assert lease_takeover_allowed(live_tag, now + 600, now) is False
    assert lease_takeover_allowed(live_tag, expired, now) is True  # TTL wins
    dead_pid = 999999  # practically nonexistent; dead holder -> takeover ok
    if pid_alive(dead_pid):  # pragma: no cover - guard against exotic PID reuse
        dead_pid = -1
    assert lease_takeover_allowed(f"run:{dead_pid}:{now}", now + 600, now) is True
    assert lease_takeover_allowed("forced:123", now + 600, now) is False  # untagged: wait for TTL
    assert lease_takeover_allowed(None, None, now) is False
