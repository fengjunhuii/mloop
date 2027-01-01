"""TASK-11 B1-B5: six tables, schema version, lease CAS, reruns, rollback."""

import sqlite3
import uuid

import pytest

from mloop import storage as storage_module
from mloop.evals.guard import GuardViolation
from mloop.evals.model import TrialOutcome, TrialRecord
from mloop.storage import SCHEMA_VERSION, StorageError, Store


def _store(tmp_path) -> Store:
    return Store(tmp_path / "mloop.db")


def _trial(task_id: str = "task-001", rep: int = 0, outcome: str = TrialOutcome.SCORED, score: float | None = 1.0, **kwargs) -> TrialRecord:
    return TrialRecord(
        trial_id=str(uuid.uuid4()),
        eval_id="demo-fix",
        variant="candidate",
        task_id=task_id,
        rep=rep,
        outcome=outcome,
        score=score,
        **kwargs,
    )


def test_b1_six_tables_exist_with_constraints(tmp_path) -> None:
    store = _store(tmp_path)
    tables = {
        row["name"]
        for row in store._conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
    }
    assert {"schema_version", "goals", "todos", "evals", "trials", "approvals", "defaults"} <= tables
    columns = {row["name"] for row in store._conn.execute("PRAGMA table_info(goals)")}
    assert {"goal_id", "title", "template_id", "eval_id", "status", "budget_rounds",
            "budget_tokens", "budget_state", "lease_owner", "lease_until", "kill_flag",
            "pause_reason", "paused_at", "created_at", "updated_at"} <= columns
    store.close()


def test_b2_schema_version_recorded(tmp_path) -> None:
    store = _store(tmp_path)
    row = store._conn.execute("SELECT version FROM schema_version").fetchone()
    assert row["version"] == SCHEMA_VERSION
    store.close()


def test_b2_mismatched_future_schema_refused(tmp_path) -> None:
    store = _store(tmp_path)
    store._conn.execute("UPDATE schema_version SET version=999")
    # reopening with a tampered version fails loudly instead of silently migrating
    with pytest.raises(StorageError, match="schema version"):
        Store(tmp_path / "mloop.db")
    store.close()


def test_b3_lease_cas_exactly_one_winner(tmp_path) -> None:
    store_a = _store(tmp_path)
    store_b = Store(tmp_path / "mloop.db")
    store_a.insert_goal({"goal_id": "g1", "title": "demo goal"})
    winner_a = store_a.acquire_lease("g1", owner="runner-a", ttl_seconds=600)
    loser_b = store_b.acquire_lease("g1", owner="runner-b", ttl_seconds=600)
    assert winner_a is True
    assert loser_b is False
    goal = store_b.get_goal("g1")
    assert goal["lease_owner"] == "runner-a"
    # expiry lets the second runner retake
    store_a._conn.execute("UPDATE goals SET lease_until=1 WHERE goal_id='g1'")
    assert store_b.acquire_lease("g1", owner="runner-b", ttl_seconds=600) is True
    store_a.close()
    store_b.close()


def test_b4_trial_rerun_supersedes_and_increments_rep(tmp_path) -> None:
    store = _store(tmp_path)
    first = _trial(rep=0)
    store.insert_trial(first)
    superseded_count = store.supersede_trials("demo-fix", "candidate", "task-001")
    assert superseded_count == 1
    second = _trial(rep=1, score=1.0)
    store.insert_trial(second)
    rows = store.list_trials(eval_id="demo-fix", variant="candidate")
    by_rep = {row.rep: row for row in rows}
    assert by_rep[0].superseded == 1
    assert by_rep[1].superseded == 0
    store.close()


def test_b4_duplicate_trial_cell_refused(tmp_path) -> None:
    store = _store(tmp_path)
    store.insert_trial(_trial(rep=0))
    with pytest.raises(StorageError, match="constraint"):
        store.insert_trial(_trial(rep=0))  # same (eval, variant, task, rep)
    store.close()


def test_b5_transaction_rollback_is_clean(tmp_path) -> None:
    store = _store(tmp_path)
    store.insert_goal({"goal_id": "g2", "title": "rollback goal"})
    with pytest.raises(RuntimeError), store._transaction():
        store._conn.execute("UPDATE goals SET status='running' WHERE goal_id='g2'")
        raise RuntimeError("boom mid-transaction")
    goal = store.get_goal("g2")
    assert goal["status"] == "draft"  # nothing persisted
    store.close()


def test_goal_title_length_validated(tmp_path) -> None:
    store = _store(tmp_path)
    with pytest.raises(StorageError, match="title"):
        store.insert_goal({"goal_id": "g3", "title": "x" * 201})
    with pytest.raises(StorageError, match="title"):
        store.insert_goal({"goal_id": "g4", "title": ""})
    store.close()


def test_settlement_idempotency_single_count(tmp_path) -> None:
    store = _store(tmp_path)
    trial = _trial(settlement_id="s-123")
    trial_id, created = store.record_trial_settlement(trial)
    assert created is True
    replay = _trial(settlement_id="s-123", score=99.0)  # same id, tampered payload
    replay_id, created_again = store.record_trial_settlement(replay)
    assert created_again is False
    assert replay_id == trial_id
    rows = store.list_trials()
    assert len(rows) == 1
    assert rows[0].score == 1.0  # original payload preserved
    store.close()


def test_ledger_roundtrip_through_guard(tmp_path) -> None:
    store = _store(tmp_path)
    row = store.append_ledger(
        tmp_path,
        "g1",
        {"iter": 0, "change": "tweak|`x`", "signal_value": "0.857", "decision": "keep",
         "evidence_ref": "digest-1", "best_pointer": 0},
        known_evidence={"digest-1"},
    )
    assert row["decision"] == "keep"
    lines = (tmp_path / "ledgers" / "g1" / "ledger.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1
    assert store.read_ledger(tmp_path, "g1")[0]["change"] == "tweak|`x`"
    store.close()


def test_store_connection_retry_absorbs_transient_cantopen(tmp_path, monkeypatch) -> None:
    """flaky-ledger family: Windows %TEMP% cold-start transient lock makes one
    connect/WAL-pragma attempt raise CANTOPEN; the bounded retry must absorb it."""
    real_connect = sqlite3.connect
    calls = {"n": 0}

    def flaky_connect(path, *args, **kwargs):
        calls["n"] += 1
        if calls["n"] == 1:
            raise sqlite3.OperationalError("unable to open database file")
        return real_connect(path, *args, **kwargs)

    monkeypatch.setattr(storage_module.sqlite3, "connect", flaky_connect)
    store = Store(tmp_path / "flaky.db")
    assert store.get_eval_row("absent") is None
    store.close()
    assert calls["n"] == 2


def test_store_connection_retry_fails_closed_after_bounded_retries(tmp_path, monkeypatch) -> None:
    """Persistent CANTOPEN is a real failure: bounded retries then raise (fail-closed)."""
    attempts = {"n": 0}

    def always_fail(path, *args, **kwargs):
        attempts["n"] += 1
        raise sqlite3.OperationalError("unable to open database file")

    monkeypatch.setattr(storage_module.sqlite3, "connect", always_fail)
    monkeypatch.setattr(storage_module.time, "sleep", lambda _s: None)
    with pytest.raises(sqlite3.OperationalError, match="unable to open database file"):
        Store(tmp_path / "never.db")
    assert attempts["n"] == storage_module._CONNECT_RETRIES


def test_read_ledger_refuses_unsafe_goal_ids(tmp_path) -> None:
    """AC-M4-6 B1: the read side mirrors the append-side guard - a traversal
    or multi-segment goal_id from the CLI never reaches the path join."""
    store = _store(tmp_path)
    try:
        mloop_dir = tmp_path / ".mloop"
        for bad in ("../evil", "a/b", "a\\b", ".", "..", "C:\\evil", "bad\x00nul"):
            with pytest.raises(GuardViolation):
                store.read_ledger(mloop_dir, bad)
        # positive control: safe single-segment ids still read (empty ledger)
        assert store.read_ledger(mloop_dir, "g1") == []
    finally:
        store.close()


def test_ledger_append_fsyncs_and_enforces_iter_monotonic(tmp_path, monkeypatch) -> None:
    """AC-M4-7 B2: every append fsyncs before returning, and a duplicate or
    backward iter is refused (ledger is the crash journal - spec 5.2 iter INT)."""
    import os

    fsync_calls: list[int] = []
    monkeypatch.setattr(os, "fsync", lambda fd: fsync_calls.append(fd))
    store = _store(tmp_path)
    try:
        store.append_ledger(tmp_path, "g1", {"iter": 0, "change": "a", "signal_value": "n/a",
                                             "decision": "unscored", "evidence_ref": None, "best_pointer": None})
        store.append_ledger(tmp_path, "g1", {"iter": 1, "change": "b", "signal_value": "n/a",
                                             "decision": "unscored", "evidence_ref": None, "best_pointer": None})
        assert len(fsync_calls) == 2, "each append must fsync before returning"
        for repeat in (1, 0):
            with pytest.raises(StorageError):
                store.append_ledger(tmp_path, "g1", {"iter": repeat, "change": "x", "signal_value": "n/a",
                                                     "decision": "unscored", "evidence_ref": None, "best_pointer": None})
        assert len(store.read_ledger(tmp_path, "g1")) == 2, "refused rows must never land"
    finally:
        store.close()
