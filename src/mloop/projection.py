"""Read-only projection layer (F6.2/F6.3, M3): one source for board + MCP.

Every payload here is served from a mode=ro SQLite connection (``Store`` is
deliberately avoided: its constructor runs schema migration, which writes).
The zero-write-path guarantee (AC-M3-1) and the MCP read-only contract share
this module so the two hosts can never drift into different read semantics.
D-11 note: ``pause_reason`` is rendered verbatim as stored; the
provider_error/eval_invalid paused edges are currently unreachable by
construction (crash/breaker paths instead) - no schema change in M3.
"""

from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path

from mloop.assets import TemplateError, load_template
from mloop.calibration import calibration_summary, read_calibration
from mloop.goals import GateReader, should_run

LEDGER_FILENAME = "ledger.jsonl"

# same Windows AV/indexer hold family as Store's connect retries
# (.harness/flaky-ledger.md): a just-closed db can be briefly locked, so the
# read-only open retries with the same bounded exponential backoff shape
_RO_RETRIES = 12
_RO_BACKOFF_CAP_S = 8.0


class ProjectionError(ValueError):
    """A projection request that cannot be served from the read-only view."""


def open_ro(db_path: Path) -> sqlite3.Connection:
    """Read-only SQLite connection (uri mode=ro): never creates/migrates/writes.

    A missing store fails fast (review F5): the bounded backoff below is for
    the Windows AV/indexer lock family, not for a permanently absent file.
    """
    path = Path(db_path)
    if not path.is_file():
        raise FileNotFoundError(f"no sqlite store at {path}")
    uri = path.resolve().as_uri() + "?mode=ro"
    last_error: sqlite3.OperationalError | None = None
    for attempt in range(_RO_RETRIES):
        try:
            conn = sqlite3.connect(uri, uri=True, isolation_level=None)
            conn.row_factory = sqlite3.Row
            return conn
        except sqlite3.OperationalError as error:
            last_error = error
            if attempt < _RO_RETRIES - 1:
                time.sleep(min(0.25 * 2**attempt, _RO_BACKOFF_CAP_S))
    assert last_error is not None
    raise last_error


class ReadOnlyGate:
    """GateReader adapter over one ro connection (goals.should_run stays single-source)."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    def get_global_flag(self, key: str) -> str | None:
        row = self._conn.execute("SELECT value FROM defaults WHERE key=?", (key,)).fetchone()
        return row["value"] if row else None

    def pending_approval_count(self, goal_id: str | None = None) -> int:
        # every execute in this module is an inline SELECT literal: the
        # zero-write AST gate (tests/test_dashboard.py) checks exactly that
        if goal_id is not None:
            row = self._conn.execute(
                "SELECT COUNT(*) AS n FROM approvals WHERE decision IS NULL AND goal_id=?",
                (goal_id,),
            ).fetchone()
        else:
            row = self._conn.execute(
                "SELECT COUNT(*) AS n FROM approvals WHERE decision IS NULL"
            ).fetchone()
        return int(row["n"])


def _read_jsonl(path: Path) -> list[dict]:
    if not path.is_file():
        return []
    rows: list[dict] = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def _metric_direction(template_id: str, mloop_dir: Path | None = None) -> str:
    try:
        template = load_template(template_id, mloop_dir=mloop_dir)
    except TemplateError:
        return "up"
    for signal in template.signals:
        if signal.role == "metric":
            return signal.direction
    return "up"


def best_from_ledger(rows: list[dict], direction: str = "up") -> dict | None:
    """Best keep snapshot (best_pointer + its signal value) per keep direction."""
    best: dict | None = None
    best_score: float | None = None
    for row in rows:
        if row.get("decision") != "keep":
            continue
        try:
            score = float(row["signal_value"])
        except (TypeError, ValueError):
            continue
        if best_score is None or (score > best_score if direction == "up" else score < best_score):
            best_score = score
            best = {"iter": row["iter"], "best_pointer": row.get("best_pointer"), "signal_value": row["signal_value"]}
    return best


# ---------------------------------------------------------------- payloads


def health_payload(mloop_dir: Path) -> dict:
    return {"ok": True, "root": str(mloop_dir)}


def goals_payload(mloop_dir: Path) -> dict:
    """Same data objects as ``mloop status --json`` (one source, two renderings).

    Each row carries ``best`` + ``calibration`` too (review F3): the board's
    Goals table renders both columns, so the payload must produce them - and
    cmd_status enriches identically so the same-shape invariant holds.
    """
    conn = open_ro(mloop_dir / "mloop.db")
    try:
        goals = [
            dict(row)
            for row in conn.execute("SELECT * FROM goals ORDER BY created_at").fetchall()
        ]
    finally:
        conn.close()
    for goal in goals:
        goal_id = goal["goal_id"]
        ledger_rows = _read_jsonl(mloop_dir / "ledgers" / goal_id / LEDGER_FILENAME)
        goal["ledger_rows"] = len(ledger_rows)
        goal["best"] = best_from_ledger(
            ledger_rows, _metric_direction(goal["template_id"], mloop_dir=mloop_dir)
        )
        goal["calibration"] = calibration_summary(read_calibration(mloop_dir, goal_id))
    return {"root": str(mloop_dir), "goals": goals}


def get_goal(mloop_dir: Path, goal_id: str) -> dict | None:
    conn = open_ro(mloop_dir / "mloop.db")
    try:
        row = conn.execute("SELECT * FROM goals WHERE goal_id=?", (goal_id,)).fetchone()
    finally:
        conn.close()
    return dict(row) if row else None


def ledger_payload(mloop_dir: Path, goal_id: str) -> dict:
    return {"goal_id": goal_id, "rows": _read_jsonl(mloop_dir / "ledgers" / goal_id / LEDGER_FILENAME)}


def calibration_payload(mloop_dir: Path, goal_id: str) -> dict:
    rows = read_calibration(mloop_dir, goal_id)
    return {"goal_id": goal_id, "rows": rows, "summary": calibration_summary(rows)}


def goal_detail_payload(mloop_dir: Path, goal_id: str) -> dict | None:
    goal = get_goal(mloop_dir, goal_id)
    if goal is None:
        return None
    ledger_rows = _read_jsonl(mloop_dir / "ledgers" / goal_id / LEDGER_FILENAME)
    goal["ledger"] = ledger_rows
    goal["calibration"] = calibration_summary(read_calibration(mloop_dir, goal_id))
    goal["best"] = best_from_ledger(
        ledger_rows, _metric_direction(goal["template_id"], mloop_dir=mloop_dir)
    )
    return goal


def approvals_payload(mloop_dir: Path, include_decided: bool = False) -> dict:
    conn = open_ro(mloop_dir / "mloop.db")
    try:
        if include_decided:
            rows = conn.execute("SELECT * FROM approvals ORDER BY rowid").fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM approvals WHERE decision IS NULL ORDER BY rowid"
            ).fetchall()
    finally:
        conn.close()
    return {"approvals": [dict(row) for row in rows]}


def reports_payload(mloop_dir: Path, goal_id: str) -> dict:
    reports_dir = mloop_dir / "reports" / goal_id
    entries: list[dict] = []
    if reports_dir.is_dir():
        for report_file in sorted(reports_dir.glob("*.json")):
            try:
                payload = json.loads(report_file.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                payload = {"unreadable": True}
            entries.append({"file": report_file.name, "payload": payload})
    return {"goal_id": goal_id, "reports": entries}


def report_for_variant(mloop_dir: Path, goal_id: str, variant: str) -> dict | None:
    """Latest archived compare report whose arms include ``variant``.

    A corrupt file is skipped (the newest-first search continues to older
    reports) but disclosed via ``unreadable_skipped`` instead of silently
    serving an older report as if it were the latest (review F-6) - the
    list endpoint marks the same files ``{"unreadable": true}``.
    """
    reports_dir = mloop_dir / "reports" / goal_id
    if not reports_dir.is_dir():
        return None
    skipped: list[str] = []
    for report_file in sorted(reports_dir.glob("*.json"), reverse=True):
        try:
            payload = json.loads(report_file.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            skipped.append(report_file.name)
            continue
        names = {
            str(payload.get("variant_a", {}).get("variant", "")),
            str(payload.get("variant_b", {}).get("variant", "")),
        }
        if variant in names:
            found: dict = {"file": report_file.name, "payload": payload}
            if skipped:
                found["unreadable_skipped"] = skipped
            return found
    return None


def should_run_payload(mloop_dir: Path, goal_id: str) -> dict | None:
    """Deterministic gate decision (F2.3) served read-only to hosts."""
    conn = open_ro(mloop_dir / "mloop.db")
    try:
        row = conn.execute("SELECT * FROM goals WHERE goal_id=?", (goal_id,)).fetchone()
        if row is None:
            return None
        goal = dict(row)
        gate: GateReader = ReadOnlyGate(conn)
        ok, reason = should_run(gate, goal)
        return {
            "goal_id": goal_id,
            "should_run": ok,
            "reason": reason,
            "status": goal["status"],
            "budget_state": goal["budget_state"],
            "eval_id": goal["eval_id"],
        }
    finally:
        conn.close()


def goal_status_payload(mloop_dir: Path, goal_id: str) -> dict | None:
    """MCP goal_status: goal row + iterations + best + calibration summary."""
    goal = get_goal(mloop_dir, goal_id)
    if goal is None:
        return None
    ledger_rows = _read_jsonl(mloop_dir / "ledgers" / goal_id / LEDGER_FILENAME)
    goal["iterations"] = len(ledger_rows)
    goal["best"] = best_from_ledger(
        ledger_rows, _metric_direction(goal["template_id"], mloop_dir=mloop_dir)
    )
    goal["calibration"] = calibration_summary(read_calibration(mloop_dir, goal_id))
    return goal


def ledger_tail_payload(mloop_dir: Path, goal_id: str, n: int = 10) -> dict:
    rows = _read_jsonl(mloop_dir / "ledgers" / goal_id / LEDGER_FILENAME)
    clamped = max(0, min(n, 100))
    # rows[-0:] is the whole list (Python -0 slice semantics), so an
    # empty tail must be returned explicitly, never sliced (review F-2)
    tail = rows[-clamped:] if clamped > 0 else []
    return {"goal_id": goal_id, "n": clamped, "rows": tail}


__all__ = [
    "LEDGER_FILENAME",
    "ProjectionError",
    "ReadOnlyGate",
    "approvals_payload",
    "best_from_ledger",
    "calibration_payload",
    "get_goal",
    "goal_detail_payload",
    "goal_status_payload",
    "goals_payload",
    "health_payload",
    "ledger_payload",
    "ledger_tail_payload",
    "open_ro",
    "report_for_variant",
    "reports_payload",
    "should_run_payload",
]
