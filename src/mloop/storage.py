"""SQLite storage: six tables, schema versioning, lease CAS, settlements (TASK-11, ITEM-24).

Spec 5.1/5.2 is the only contract. sqlite3 stdlib, WAL mode, no ORM.
Settlement idempotency: a repeated settlement with the same id returns the
original row and never double-counts. Ledger rows go through the guard
validator before they may touch disk.
"""

from __future__ import annotations

import json
import os
import sqlite3
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from mloop.evals.guard import (
    LEDGER_DECISIONS,
    GuardViolation,
    assert_no_path_traversal,
    digest_file,
    sanitize_line_value,
    validate_ledger_row,
)
from mloop.evals.model import TrialOutcome, TrialRecord

SCHEMA_VERSION = 1

GOAL_STATUSES = ("draft", "running", "paused", "blocked", "report_only", "done", "archived")
PAUSE_REASONS = ("provider_error", "kill_switch", "manual", "eval_invalid", "tool_error_fuse")
BUDGET_STATES = ("ok", "warn", "exhausted")
TODO_STATUSES = ("open", "claimed", "done", "blocked", "skipped")
APPROVAL_DECISIONS = ("approved", "denied", "always_deny")

# flaky-ledger family (.harness/flaky-ledger.md): on Windows %TEMP% an
# AV/indexer can hold a fresh or just-closed db/-wal/-shm for tens of seconds
# under full-suite file churn - 5 occurrences recorded, the latest (run
# autopilot-20270101-131747 smoke) exhausted the rw4 8-attempt/~9s linear
# window. Exponential backoff spans ~56s worst case and is paid only on the
# failure path. Persistent failures still raise, and StorageError findings
# (schema mismatch) are never retried - only sqlite3.OperationalError is.
_CONNECT_RETRIES = 12
_CONNECT_BACKOFF_CAP_S = 8.0

_SCHEMA = """
CREATE TABLE IF NOT EXISTS schema_version (
  version INTEGER NOT NULL,
  applied_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS goals (
  goal_id TEXT PRIMARY KEY,
  title TEXT NOT NULL,
  template_id TEXT NOT NULL,
  eval_id TEXT,
  status TEXT NOT NULL DEFAULT 'draft',
  budget_rounds INTEGER NOT NULL DEFAULT 8,
  budget_tokens INTEGER NOT NULL DEFAULT 200000,
  budget_state TEXT NOT NULL DEFAULT 'ok',
  lease_owner TEXT,
  lease_until INTEGER,
  kill_flag INTEGER NOT NULL DEFAULT 0,
  pause_reason TEXT,
  paused_at INTEGER,
  created_at INTEGER NOT NULL,
  updated_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS todos (
  todo_id TEXT PRIMARY KEY,
  goal_id TEXT NOT NULL REFERENCES goals(goal_id),
  kind TEXT NOT NULL,
  title TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'open',
  claimed_by TEXT,
  settlement_id TEXT
);
CREATE TABLE IF NOT EXISTS evals (
  eval_id TEXT PRIMARY KEY,
  signal_type TEXT NOT NULL,
  task_count INTEGER NOT NULL,
  freeze_digest TEXT,
  frozen_at INTEGER,
  repair_reason TEXT,
  validity TEXT NOT NULL DEFAULT 'draft'
);
CREATE TABLE IF NOT EXISTS trials (
  trial_id TEXT PRIMARY KEY,
  eval_id TEXT NOT NULL,
  variant TEXT NOT NULL,
  task_id TEXT NOT NULL,
  rep INTEGER NOT NULL,
  outcome TEXT NOT NULL,
  score REAL,
  latency_ms INTEGER NOT NULL DEFAULT 0,
  tokens_in INTEGER NOT NULL DEFAULT 0,
  tokens_out INTEGER NOT NULL DEFAULT 0,
  superseded INTEGER NOT NULL DEFAULT 0,
  evidence_digest TEXT,
  settlement_id TEXT,
  created_at INTEGER NOT NULL,
  UNIQUE (eval_id, variant, task_id, rep)
);
CREATE TABLE IF NOT EXISTS approvals (
  approval_id TEXT PRIMARY KEY,
  goal_id TEXT NOT NULL REFERENCES goals(goal_id),
  action TEXT NOT NULL,
  preview_payload TEXT NOT NULL,
  decision TEXT,
  decided_by TEXT,
  decided_at INTEGER
);
CREATE TABLE IF NOT EXISTS defaults (
  key TEXT PRIMARY KEY,
  value TEXT NOT NULL
);
"""


class StorageError(Exception):
    """Storage-level violation (duplicate settlement, lease conflict...)."""


class Store:
    """One SQLite file, one connection; use Store(db_path) per process.

    ``evidence_root`` arms the strict anti-implant recheck: scored trials may
    only settle when a runner-written evidence file under the runs tree hashes
    to their digest. Production run/compare paths pass ``<mloop>/runs``; plain
    ``Store(db)`` keeps the legacy lax semantics (unit-level fixtures).
    """

    def __init__(self, db_path: Path | str, *, evidence_root: Path | None = None) -> None:
        self.db_path = Path(db_path)
        self.evidence_root = Path(evidence_root) if evidence_root is not None else None
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = self._open_connection()

    def _open_connection(self) -> sqlite3.Connection:
        last_error: sqlite3.OperationalError | None = None
        for attempt in range(_CONNECT_RETRIES):
            conn: sqlite3.Connection | None = None
            try:
                conn = sqlite3.connect(str(self.db_path), isolation_level=None)
                conn.row_factory = sqlite3.Row
                conn.execute("PRAGMA journal_mode=WAL")
                conn.execute("PRAGMA foreign_keys=ON")
                self._conn = conn
                self._migrate()
                return conn
            except sqlite3.OperationalError as error:
                last_error = error
                if conn is not None:
                    conn.close()
                if attempt < _CONNECT_RETRIES - 1:
                    time.sleep(min(0.25 * 2**attempt, _CONNECT_BACKOFF_CAP_S))
        assert last_error is not None
        raise last_error

    def close(self) -> None:
        self._conn.close()

    def _migrate(self) -> None:
        # executescript commits implicitly (stdlib sqlite3), so DDL runs outside
        # the version transaction; every statement is idempotent IF NOT EXISTS
        self._conn.executescript(_SCHEMA)
        with self._transaction():
            row = self._conn.execute("SELECT version FROM schema_version").fetchone()
            if row is None:
                self._conn.execute(
                    "INSERT INTO schema_version (version, applied_at) VALUES (?, ?)",
                    (SCHEMA_VERSION, int(time.time())),
                )
            elif row["version"] != SCHEMA_VERSION:
                raise StorageError(f"schema version {row['version']} != {SCHEMA_VERSION}")

    @contextmanager
    def _transaction(self) -> Iterator[None]:
        self._conn.execute("BEGIN IMMEDIATE")
        try:
            yield
        except BaseException:
            self._conn.execute("ROLLBACK")
            raise
        else:
            self._conn.execute("COMMIT")

    # ------------------------------------------------------------------ goals

    def insert_goal(self, goal: dict) -> str:
        now = int(time.time())
        title = str(goal["title"])
        if not 1 <= len(title) <= 200:
            raise StorageError(f"goal title must be 1-200 chars, got {len(title)}")
        if not goal.get("goal_id"):
            raise StorageError("goal_id is required")
        # a goal created under an active global kill switch starts killed (F2.6)
        inherited_kill = 1 if self.get_global_flag("kill_flag") == "1" else 0
        with self._transaction():
            self._conn.execute(
                """INSERT INTO goals (goal_id, title, template_id, eval_id, status,
                   budget_rounds, budget_tokens, budget_state, kill_flag,
                   created_at, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    goal["goal_id"],
                    goal["title"],
                    goal.get("template_id", "optimize-loop"),
                    goal.get("eval_id"),
                    goal.get("status", "draft"),
                    goal.get("budget_rounds", 8),
                    goal.get("budget_tokens", 200000),
                    goal.get("budget_state", "ok"),
                    inherited_kill,
                    now,
                    now,
                ),
            )
        return goal["goal_id"]

    def get_goal(self, goal_id: str) -> dict | None:
        row = self._conn.execute("SELECT * FROM goals WHERE goal_id=?", (goal_id,)).fetchone()
        return dict(row) if row else None

    def list_goals(self) -> list[dict]:
        rows = self._conn.execute("SELECT * FROM goals ORDER BY created_at").fetchall()
        return [dict(row) for row in rows]

    def update_goal(self, goal_id: str, **fields: object) -> None:
        if not fields:
            return
        allowed = {
            "status",
            "eval_id",
            "budget_state",
            "budget_rounds",
            "budget_tokens",
            "lease_owner",
            "lease_until",
            "kill_flag",
            "pause_reason",
            "paused_at",
            "template_id",
            "title",
        }
        unknown = set(fields) - allowed
        if unknown:
            raise StorageError(f"unknown goal fields: {sorted(unknown)}")
        assignments = ", ".join(f"{name}=?" for name in fields)
        values = list(fields.values()) + [int(time.time()), goal_id]
        with self._transaction():
            self._conn.execute(
                f"UPDATE goals SET {assignments}, updated_at=? WHERE goal_id=?", values
            )

    def acquire_lease(self, goal_id: str, owner: str, ttl_seconds: int = 600) -> bool:
        """Atomic CAS: exactly one caller wins; expired leases may be retaken."""
        now = int(time.time())
        with self._transaction():
            cursor = self._conn.execute(
                """UPDATE goals SET lease_owner=?, lease_until=?, updated_at=?
                   WHERE goal_id=? AND (lease_until IS NULL OR lease_until < ?)""",
                (owner, now + ttl_seconds, now, goal_id, now),
            )
            return cursor.rowcount == 1

    def release_lease(self, goal_id: str, owner: str) -> bool:
        """Only the owner may release; a forced takeover cannot be undone here."""
        with self._transaction():
            cursor = self._conn.execute(
                """UPDATE goals SET lease_owner=NULL, lease_until=NULL, updated_at=?
                   WHERE goal_id=? AND lease_owner=?""",
                (int(time.time()), goal_id, owner),
            )
            return cursor.rowcount == 1

    def renew_lease(self, goal_id: str, owner: str, ttl_seconds: int = 600) -> bool:
        """Heartbeat: extend the lease while this owner still holds it (X10).

        Owner-matched CAS: returns False once anybody else holds the lease
        (expired-and-retaken, or force-taken) - the caller must stop claiming
        new iterations. Renewal while unchallenged succeeds even past the old
        deadline, which is what keeps a legal long run (judge serial > TTL)
        from opening a dual-writer window.
        """
        now = int(time.time())
        with self._transaction():
            cursor = self._conn.execute(
                """UPDATE goals SET lease_until=?, updated_at=?
                   WHERE goal_id=? AND lease_owner=?""",
                (now + ttl_seconds, now, goal_id, owner),
            )
            return cursor.rowcount == 1

    def takeover_lease(self, goal_id: str, expect_owner: str, new_owner: str, ttl_seconds: int = 600) -> bool:
        """CAS takeover of a provably dead holder's lease (X10, --resume path).

        Matches on the exact previous owner, so two simultaneous resumes see
        one winner; the caller must have verified liveness first.
        """
        now = int(time.time())
        with self._transaction():
            cursor = self._conn.execute(
                """UPDATE goals SET lease_owner=?, lease_until=?, updated_at=?
                   WHERE goal_id=? AND lease_owner=?""",
                (new_owner, now + ttl_seconds, now, goal_id, expect_owner),
            )
            return cursor.rowcount == 1

    def force_lease(self, goal_id: str, owner: str, ttl_seconds: int = 600) -> bool:
        """Unconditional human-forced takeover (`goal lease --force` + audit)."""
        now = int(time.time())
        with self._transaction():
            cursor = self._conn.execute(
                """UPDATE goals SET lease_owner=?, lease_until=?, updated_at=?
                   WHERE goal_id=?""",
                (owner, now + ttl_seconds, now, goal_id),
            )
            return cursor.rowcount == 1

    def set_kill_flag(self, on: bool) -> None:
        self.update_goal_flags_all(1 if on else 0)

    def update_goal_flags_all(self, value: int) -> None:
        with self._transaction():
            self._conn.execute("UPDATE goals SET kill_flag=?, updated_at=?", (value, int(time.time())))

    # ------------------------------------------------------------------ global flags (F2.6 kill switch)

    def set_global_flag(self, key: str, value: str) -> None:
        with self._transaction():
            self._conn.execute(
                "INSERT INTO defaults (key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                (key, value),
            )

    def get_global_flag(self, key: str) -> str | None:
        row = self._conn.execute("SELECT value FROM defaults WHERE key=?", (key,)).fetchone()
        return row["value"] if row else None

    def now(self) -> int:
        return int(time.time())

    # ------------------------------------------------------------------ todos (F2.2 five states)

    def insert_todo(self, goal_id: str, kind: str, title: str, todo_id: str) -> str:
        if kind not in ("iterate", "verify", "report", "approve"):
            raise StorageError(f"invalid todo kind: {kind!r}")
        if not 1 <= len(title) <= 200:
            raise StorageError(f"todo title must be 1-200 chars, got {len(title)}")
        with self._transaction():
            self._conn.execute(
                "INSERT INTO todos (todo_id, goal_id, kind, title, status) VALUES (?, ?, ?, ?, 'open')",
                (todo_id, goal_id, kind, title),
            )
        return todo_id

    def get_todo(self, todo_id: str) -> dict | None:
        row = self._conn.execute("SELECT * FROM todos WHERE todo_id=?", (todo_id,)).fetchone()
        return dict(row) if row else None

    def list_todos(self, goal_id: str) -> list[dict]:
        rows = self._conn.execute(
            "SELECT * FROM todos WHERE goal_id=? ORDER BY rowid", (goal_id,)
        ).fetchall()
        return [dict(row) for row in rows]

    def claim_todo(self, todo_id: str, claimed_by: str) -> bool:
        """CAS open->claimed: two claimants race, exactly one wins."""
        with self._transaction():
            cursor = self._conn.execute(
                "UPDATE todos SET status='claimed', claimed_by=? WHERE todo_id=? AND status='open'",
                (claimed_by, todo_id),
            )
            return cursor.rowcount == 1

    def settle_todo(self, todo_id: str, settlement_id: str, *, done: bool = True) -> bool:
        """claimed->done with the settlement idempotency key recorded."""
        new_status = "done" if done else "blocked"
        with self._transaction():
            cursor = self._conn.execute(
                "UPDATE todos SET status=?, settlement_id=? WHERE todo_id=? AND status='claimed'",
                (new_status, settlement_id, todo_id),
            )
            return cursor.rowcount == 1

    def update_todo_status(self, todo_id: str, new_status: str) -> bool:
        if new_status not in TODO_STATUSES:
            raise StorageError(f"invalid todo status: {new_status!r}")
        with self._transaction():
            cursor = self._conn.execute(
                "UPDATE todos SET status=? WHERE todo_id=?", (new_status, todo_id)
            )
            return cursor.rowcount == 1

    # ------------------------------------------------------------------ approvals queue (F2.4)

    def insert_approval(self, goal_id: str, action: str, preview_payload: str, approval_id: str) -> str:
        with self._transaction():
            self._conn.execute(
                """INSERT INTO approvals (approval_id, goal_id, action, preview_payload)
                   VALUES (?, ?, ?, ?)""",
                (approval_id, goal_id, action, preview_payload),
            )
        return approval_id

    def get_approval(self, approval_id: str) -> dict | None:
        row = self._conn.execute(
            "SELECT * FROM approvals WHERE approval_id=?", (approval_id,)
        ).fetchone()
        return dict(row) if row else None

    def list_approvals(self, goal_id: str | None = None, pending_only: bool = False) -> list[dict]:
        query = "SELECT * FROM approvals WHERE 1=1"
        params: list[object] = []
        if goal_id is not None:
            query += " AND goal_id=?"
            params.append(goal_id)
        if pending_only:
            query += " AND decision IS NULL"
        rows = self._conn.execute(query + " ORDER BY rowid", params).fetchall()
        return [dict(row) for row in rows]

    def pending_approval_count(self, goal_id: str | None = None) -> int:
        query = "SELECT COUNT(*) AS n FROM approvals WHERE decision IS NULL"
        params: list[object] = []
        if goal_id is not None:
            query += " AND goal_id=?"
            params.append(goal_id)
        return self._conn.execute(query, params).fetchone()["n"]

    def decide_approval(self, approval_id: str, decision: str, decided_by: str) -> bool:
        if decision not in APPROVAL_DECISIONS:
            raise StorageError(f"invalid approval decision: {decision!r}")
        with self._transaction():
            cursor = self._conn.execute(
                """UPDATE approvals SET decision=?, decided_by=?, decided_at=?
                   WHERE approval_id=? AND decision IS NULL""",
                (decision, decided_by, int(time.time()), approval_id),
            )
            return cursor.rowcount == 1

    def has_always_deny(self, goal_id: str, action: str) -> bool:
        row = self._conn.execute(
            "SELECT COUNT(*) AS n FROM approvals WHERE goal_id=? AND action=? AND decision='always_deny'",
            (goal_id, action),
        ).fetchone()
        return row["n"] > 0

    # ------------------------------------------------------------------ evals mirror

    def upsert_eval(self, eval_id: str, signal_type: str, task_count: int, **fields: object) -> None:
        with self._transaction():
            existing = self._conn.execute(
                "SELECT eval_id FROM evals WHERE eval_id=?", (eval_id,)
            ).fetchone()
            if existing is None:
                self._conn.execute(
                    """INSERT INTO evals (eval_id, signal_type, task_count, freeze_digest,
                       frozen_at, repair_reason, validity) VALUES (?, ?, ?, ?, ?, ?, ?)""",
                    (
                        eval_id,
                        signal_type,
                        task_count,
                        fields.get("freeze_digest"),
                        fields.get("frozen_at"),
                        fields.get("repair_reason"),
                        str(fields.get("validity", "draft")),
                    ),
                )
            else:
                assignments = ", ".join(f"{name}=?" for name in fields)
                self._conn.execute(
                    f"UPDATE evals SET {assignments} WHERE eval_id=?",
                    [*list(fields.values()), eval_id],
                )

    def get_eval_row(self, eval_id: str) -> dict | None:
        row = self._conn.execute("SELECT * FROM evals WHERE eval_id=?", (eval_id,)).fetchone()
        return dict(row) if row else None

    # ------------------------------------------------------------------ trials

    def _verify_provenance(self, trial: TrialRecord) -> None:
        """R-A finding 2 (M2 first fix): independent store-boundary recheck.

        A scored trial must cite an evidence file the runner actually wrote
        under the runs tree (any goal dir, matching rep/task cell) that hashes
        to its digest. Direct Store writes carrying a planted digest are
        refused here - the cmd_run guard validation alone is self-fulfilling.
        """
        if trial.outcome != TrialOutcome.SCORED or self.evidence_root is None:
            return
        assert_no_path_traversal(trial.task_id)
        assert trial.evidence_digest is not None
        for candidate in sorted(self.evidence_root.glob(f"*/{trial.rep}/{trial.task_id}.json")):
            if digest_file(candidate) == trial.evidence_digest:
                return
        raise GuardViolation(
            f"planted score refused: no runner evidence file matches the digest of "
            f"task {trial.task_id!r} rep {trial.rep}"
        )

    def insert_trial(self, trial: TrialRecord) -> str:
        if trial.outcome not in TrialOutcome.ALL:
            raise StorageError(f"invalid trial outcome: {trial.outcome!r}")
        self._verify_provenance(trial)
        values = self._trial_values(trial)
        with self._transaction():
            try:
                self._conn.execute(
                    """INSERT INTO trials (trial_id, eval_id, variant, task_id, rep, outcome,
                       score, latency_ms, tokens_in, tokens_out, superseded, evidence_digest,
                       settlement_id, created_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    values,
                )
            except sqlite3.IntegrityError as error:
                raise StorageError(f"trial constraint refused: {error}") from error
        return trial.trial_id

    def _trial_values(self, trial: TrialRecord) -> list[object]:
        return [
            trial.trial_id,
            trial.eval_id,
            trial.variant,
            trial.task_id,
            trial.rep,
            trial.outcome,
            trial.score,
            trial.latency_ms,
            trial.tokens_in,
            trial.tokens_out,
            trial.superseded,
            trial.evidence_digest,
            trial.settlement_id,
            trial.created_at or int(time.time()),
        ]

    def supersede_trials(self, eval_id: str, variant: str, task_id: str) -> int:
        """Mark every live row of this cell superseded=1 (rerun protocol)."""
        with self._transaction():
            cursor = self._conn.execute(
                "UPDATE trials SET superseded=1 WHERE eval_id=? AND variant=? AND task_id=? AND superseded=0",
                (eval_id, variant, task_id),
            )
            return cursor.rowcount

    def list_trials(self, eval_id: str | None = None, variant: str | None = None) -> list[TrialRecord]:
        query = "SELECT * FROM trials WHERE 1=1"
        params: list[object] = []
        if eval_id is not None:
            query += " AND eval_id=?"
            params.append(eval_id)
        if variant is not None:
            query += " AND variant=?"
            params.append(variant)
        rows = self._conn.execute(query + " ORDER BY created_at, rep", params).fetchall()
        return [
            TrialRecord(
                trial_id=row["trial_id"],
                eval_id=row["eval_id"],
                variant=row["variant"],
                task_id=row["task_id"],
                rep=row["rep"],
                outcome=row["outcome"],
                score=row["score"],
                latency_ms=row["latency_ms"],
                tokens_in=row["tokens_in"],
                tokens_out=row["tokens_out"],
                superseded=row["superseded"],
                evidence_digest=row["evidence_digest"],
                settlement_id=row["settlement_id"],
                created_at=row["created_at"],
            )
            for row in rows
        ]

    def record_trial_settlement(self, trial: TrialRecord) -> tuple[str, bool]:
        """Idempotency: same settlement_id never double-counts (returns (id, created))."""
        if not trial.settlement_id:
            self.insert_trial(trial)
            return trial.trial_id, True
        with self._transaction():
            existing = self._conn.execute(
                "SELECT trial_id FROM trials WHERE settlement_id=?",
                (trial.settlement_id,),
            ).fetchone()
            if existing is not None:
                return existing["trial_id"], False
            self._verify_provenance(trial)
            self._conn.execute(
                """INSERT INTO trials (trial_id, eval_id, variant, task_id, rep, outcome,
                   score, latency_ms, tokens_in, tokens_out, superseded, evidence_digest,
                   settlement_id, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    trial.trial_id,
                    trial.eval_id,
                    trial.variant,
                    trial.task_id,
                    trial.rep,
                    trial.outcome,
                    trial.score,
                    trial.latency_ms,
                    trial.tokens_in,
                    trial.tokens_out,
                    trial.superseded,
                    trial.evidence_digest,
                    trial.settlement_id,
                    trial.created_at or int(time.time()),
                ),
            )
        return trial.trial_id, True

    # ------------------------------------------------------------------ ledger (JSONL file)

    def append_ledger(
        self,
        mloop_dir: Path,
        goal_id: str,
        row: dict,
        *,
        known_evidence: set[str] | None = None,
    ) -> dict:
        """Validate through the guard, then append exactly one canonical JSON line."""
        canonical = validate_ledger_row(row, known_evidence=known_evidence)
        assert_no_path_traversal(goal_id)
        if "/" in goal_id or "\\" in goal_id or goal_id in {".", ".."}:
            raise GuardViolation(f"goal_id must be a single safe path segment: {goal_id!r}")
        existing = self.read_ledger(mloop_dir, goal_id)
        # spec 5.2: ledger iter is INT monotonic per goal - a duplicate or
        # backward iter would silently fork the iteration history (AC-M4-7)
        if existing and row["iter"] <= max(r["iter"] for r in existing):
            raise StorageError(
                f"ledger iter must be strictly increasing: got {row['iter']}, "
                f"goal {goal_id} already has iter {max(r['iter'] for r in existing)}"
            )
        ledger_dir = Path(mloop_dir) / "ledgers" / sanitize_line_value(goal_id)
        ledger_dir.mkdir(parents=True, exist_ok=True)
        ledger_file = ledger_dir / "ledger.jsonl"
        with ledger_file.open("a", encoding="utf-8") as handle:
            handle.write(canonical + "\n")
            handle.flush()
            os.fsync(handle.fileno())  # the ledger is the crash journal: land on disk before returning
        return json.loads(canonical)

    def read_ledger(self, mloop_dir: Path, goal_id: str) -> list[dict]:
        # read side mirrors the append-side guard (AC-M4-6): a traversal id
        # from the CLI must never reach the ledger path join
        assert_no_path_traversal(goal_id)
        if "/" in goal_id or "\\" in goal_id or goal_id in {".", ".."}:
            raise GuardViolation(f"goal_id must be a single safe path segment: {goal_id!r}")
        ledger_file = Path(mloop_dir) / "ledgers" / sanitize_line_value(goal_id) / "ledger.jsonl"
        if not ledger_file.is_file():
            return []
        rows: list[dict] = []
        with ledger_file.open("r", encoding="utf-8") as handle:
            for line in handle:
                line = line.strip()
                if line:
                    rows.append(json.loads(line))
        return rows

    def trial_digests(self) -> set[str]:
        rows = self._conn.execute(
            "SELECT DISTINCT evidence_digest FROM trials WHERE evidence_digest IS NOT NULL"
        ).fetchall()
        return {row["evidence_digest"] for row in rows}

    def max_trial_rep(self, eval_id: str, variant: str) -> int:
        """Highest rep ever used in this cell (superseded included), -1 when empty.

        A resumed iteration takes max+1 as its rep so a redo never collides
        with rows left behind by a kill inside the settlement window (F-01).
        """
        row = self._conn.execute(
            "SELECT MAX(rep) AS top FROM trials WHERE eval_id=? AND variant=?",
            (eval_id, variant),
        ).fetchone()
        return row["top"] if row is not None and row["top"] is not None else -1


__all__ = [
    "APPROVAL_DECISIONS",
    "BUDGET_STATES",
    "GOAL_STATUSES",
    "LEDGER_DECISIONS",
    "PAUSE_REASONS",
    "SCHEMA_VERSION",
    "TODO_STATUSES",
    "StorageError",
    "Store",
]
