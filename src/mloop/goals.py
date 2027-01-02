"""Goal state machine, should-run gate, circuit breakers (TASK-3/4/8; AC-M2-3).

The transition table is the spec 4.2 edge set and nothing else - every status
change goes through :func:`transition_goal`, so illegal edges are unreachable
from the CLI and the API alike. ``should_run`` is the deterministic control
plane gate: zero LLM calls by construction (F2.3).
"""

from __future__ import annotations

import os
import sqlite3
import threading
import time
from pathlib import Path
from typing import Protocol

from mloop.approvals import write_audit
from mloop.errors import MLoopError
from mloop.storage import PAUSE_REASONS, StorageError, Store

GOAL_TRANSITIONS: dict[str, frozenset[str]] = {
    "draft": frozenset({"running", "paused"}),
    "running": frozenset({"paused", "blocked", "report_only", "done"}),
    "paused": frozenset({"running", "archived"}),
    "blocked": frozenset({"running", "archived"}),
    "report_only": frozenset({"running", "done", "paused"}),
    "done": frozenset({"archived"}),
    "archived": frozenset(),
}

# heartbeat store-init retry shape mirrors Store._CONNECT_RETRIES: the
# flaky-ledger AV-hold family lasts tens of seconds under full-suite churn,
# and the heartbeat thread has no caller to surface the error - it must
# out-wait the hold or fail loudly via lost + audit row (AC-M4-2).
_HB_INIT_RETRIES = 12
_HB_INIT_BACKOFF_CAP_S = 8.0


class TransitionError(MLoopError):
    """A goal status change outside the spec 4.2 edge set."""


def validate_transition(current: str, new: str) -> None:
    """Raise unless ``current -> new`` is a legal edge (table-driven core)."""
    if current not in GOAL_TRANSITIONS:
        raise TransitionError(f"unknown goal status: {current!r}")
    if new not in GOAL_TRANSITIONS:
        raise TransitionError(f"unknown goal status: {new!r}")
    if new == current:
        return
    if new not in GOAL_TRANSITIONS[current]:
        raise TransitionError(f"illegal goal transition: {current!r} -> {new!r} (spec 4.2)")


def transition_goal(
    store: Store,
    goal_id: str,
    new_status: str,
    *,
    pause_reason: str | None = None,
    current: dict | None = None,
) -> dict:
    """Validated status change; returns the refreshed goal row."""
    goal = current if current is not None else store.get_goal(goal_id)
    if goal is None:
        raise TransitionError(f"unknown goal: {goal_id}")
    validate_transition(goal["status"], new_status)
    if pause_reason is not None and pause_reason not in PAUSE_REASONS:
        raise TransitionError(f"pause_reason {pause_reason!r} not in {PAUSE_REASONS}")
    fields: dict[str, object] = {"status": new_status}
    if new_status == "paused":
        fields["paused_at"] = store.now()
    elif goal["status"] == "paused":
        fields["paused_at"] = None
    if pause_reason is not None:
        fields["pause_reason"] = pause_reason
    elif goal["status"] == "paused" and new_status != "paused":
        fields["pause_reason"] = None
    store.update_goal(goal_id, **fields)
    updated = store.get_goal(goal_id)
    assert updated is not None
    return updated


class GateReader(Protocol):
    """The read-only surface ``should_run`` needs (F2.3 gate, M3 read-only hosts).

    ``Store`` satisfies this structurally; projection.py's ReadOnlyGate feeds
    the same gate logic from a mode=ro connection so hosts never touch a
    migrating (writing) Store.
    """

    def get_global_flag(self, key: str) -> str | None: ...

    def pending_approval_count(self, goal_id: str | None = None) -> int: ...


def should_run(reader: GateReader, goal: dict) -> tuple[bool, str]:
    """Deterministic pre-flight gate (spec 4.1 step 4), zero model calls.

    Quota note: the budget gauge is per-run (M1口径), so exhaustion is enforced
    deterministically inside the run loop via ``consume_round``; the persisted
    ``budget_state`` mirrors the last run's gauge for doctor/budget display and
    is not a pre-run refusal condition (a fresh run starts a fresh gauge).
    """
    if goal["kill_flag"] or reader.get_global_flag("kill_flag") == "1":
        return False, "kill switch is active (mloop unhalt to clear)"
    if goal["status"] not in ("draft", "running"):
        return False, f"goal status {goal['status']!r} refuses run"
    if not goal["eval_id"]:
        return False, "goal has no eval bound; bind with 'mloop goal new --eval' (keep hard gate)"
    pending = reader.pending_approval_count()
    if pending:
        return False, f"{pending} approval(s) pending; run refuses (approval queue not empty)"
    return True, "ok"


def count_trailing(rows: list[dict], decisions: tuple[str, ...]) -> int:
    """Length of the tail of consecutive ledger rows whose decision is in the set."""
    count = 0
    for row in reversed(rows):
        if row.get("decision") in decisions:
            count += 1
        else:
            break
    return count


CRASH_CIRCUIT = 3  # spec 5.4: consecutive-crash breaker (goal lifetime)
UNSCORED_CIRCUIT = 3  # spec 5.4 / X9: consecutive-unscored breaker


def circuit_breaker_tripped(
    ledger_rows: list[dict],
    crash_limit: int = CRASH_CIRCUIT,
    unscored_limit: int = UNSCORED_CIRCUIT,
) -> str | None:
    """'crash' / 'unscored' when the consecutive tail reached the breaker, else None.

    AC-M4-9: cmd_run passes the workspace mloop.toml [runner] thresholds here;
    the defaults stay the spec 5.4 values.
    """
    if count_trailing(ledger_rows, ("crash",)) >= crash_limit:
        return "crash"
    if count_trailing(ledger_rows, ("unscored",)) >= unscored_limit:
        return "unscored"
    return None


# ---------------------------------------------------------------- lease liveness (F-02: X10 takeover)


def lease_owner_tag(prefix: str = "run") -> str:
    """Lease owner that carries the holder's PID so a crashed holder is provable."""
    return f"{prefix}:{os.getpid()}:{int(time.time())}"


def lease_owner_pid(owner: str | None) -> int | None:
    """PID from a '<prefix>:<pid>:<ts>' owner tag; None for untagged owners."""
    if not owner:
        return None
    parts = owner.split(":")
    if len(parts) == 3 and parts[1].isdigit():
        return int(parts[1])
    return None


def pid_alive(pid: int) -> bool:
    """True when a process with this PID exists right now (stdlib only).

    Windows cannot use os.kill(pid, 0) - any other signal value terminates the
    target - so liveness goes through OpenProcess + a zero-timeout wait.
    """
    if pid <= 0:
        return False
    if os.name == "nt":
        import ctypes

        SYNCHRONIZE = 0x00100000
        WAIT_OBJECT_0 = 0
        kernel32 = ctypes.windll.kernel32  # type: ignore[attr-defined]
        handle = kernel32.OpenProcess(SYNCHRONIZE, False, pid)
        if not handle:
            return False
        try:
            return kernel32.WaitForSingleObject(handle, 0) != WAIT_OBJECT_0
        finally:
            kernel32.CloseHandle(handle)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        pass
    return True


def lease_takeover_allowed(owner: str | None, lease_until: int | None, now: int) -> bool:
    """--resume may take over only a provably dead holder's lease (X10).

    Allowed when the lease expired, or when the owner carries a PID tag and
    that process no longer exists. Untagged owners (manual ``goal lease
    --force``, legacy rows) stay untouchable until the TTL runs out.
    """
    if lease_until is not None and lease_until < now:
        return True
    pid = lease_owner_pid(owner)
    return pid is not None and not pid_alive(pid)


class LeaseHeartbeat:
    """Background lease renewal for a running iteration loop (X10, R-A finding 3).

    A legal long run (single-step timeout is 600s and serial judges can exceed
    one lease TTL) would otherwise let its lease expire mid-run and open a
    dual-writer window. The heartbeat owns its own Store connection (sqlite3
    connections are not thread-shared) and renews every ``interval`` seconds.
    When a renewal fails the lease is lost - ``lost`` flips True and the run
    loop must stop claiming new iterations.
    """

    def __init__(
        self,
        db_path: Path,
        goal_id: str,
        owner: str,
        ttl_seconds: int = 600,
        interval: float | None = None,
    ) -> None:
        self._db_path = Path(db_path)
        self._goal_id = goal_id
        self._owner = owner
        self._ttl = ttl_seconds
        self._interval = interval if interval is not None else max(ttl_seconds / 3.0, 1.0)
        self._lost = threading.Event()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        self._thread = threading.Thread(
            target=self._loop, name="mloop-lease-heartbeat", daemon=True
        )
        self._thread.start()

    def _loop(self) -> None:
        # AC-M4-2: store construction used to sit outside any retry, so an
        # AV/indexer hold or long lock past one connect attempt killed this
        # thread silently and ``lost`` never flipped - reopening exactly the
        # dual-writer window the heartbeat exists to close. Bounded retries in
        # the Store._CONNECT_RETRIES shape, then an honest lost + audit row,
        # then exit.
        store: Store | None = None
        try:
            for attempt in range(_HB_INIT_RETRIES):
                try:
                    store = Store(self._db_path)
                    break
                except (sqlite3.OperationalError, StorageError, OSError):
                    # AC-M4-2 residual: Store() can also raise StorageError
                    # (schema mismatch) or OSError (mkdir/disk) - any of those
                    # escaping this thread would be the same silent death the
                    # bounded retries exist to prevent. Retry the whole family,
                    # then fall through to honest lost + audit.
                    if attempt < _HB_INIT_RETRIES - 1:
                        time.sleep(min(0.25 * 2**attempt, _HB_INIT_BACKOFF_CAP_S))
            if store is None:
                self._lost.set()  # first: the run-side poll (cli lost check) must win even if the audit write fails
                write_audit(
                    self._db_path.parent,
                    {
                        "action": "lease_lost",
                        "goal_id": self._goal_id,
                        "reason": "heartbeat_store_init",
                    },
                )
                return
            while not self._stop.wait(self._interval):
                try:
                    if not store.renew_lease(self._goal_id, self._owner, ttl_seconds=self._ttl):
                        self._lost.set()
                        return
                except sqlite3.Error:
                    # transient contention (locked db): retry on the next tick;
                    # only the owner-matched CAS returning False proves loss
                    continue
        finally:
            if store is not None:
                store.close()

    @property
    def lost(self) -> bool:
        return self._lost.is_set()

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=5)


__all__ = [
    "CRASH_CIRCUIT",
    "GOAL_TRANSITIONS",
    "UNSCORED_CIRCUIT",
    "GateReader",
    "LeaseHeartbeat",
    "TransitionError",
    "circuit_breaker_tripped",
    "count_trailing",
    "lease_owner_pid",
    "lease_owner_tag",
    "lease_takeover_allowed",
    "pid_alive",
    "should_run",
    "transition_goal",
    "validate_transition",
]
