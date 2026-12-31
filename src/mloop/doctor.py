"""Doctor health score 0-100 + top-3 actions (F5.3, TASK-11; AC-M2-9).

Exit codes: 0 = healthy (no blocking finding, no warning), 1 = warnings, 2 =
blocking (the workspace cannot run loops at all). Deductions only shape the
score and the top-3 ranking; the exit code comes from the severities.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from pathlib import Path

from mloop.safety import SAFETY_FILE
from mloop.storage import Store

SEV_OK = "ok"
SEV_WARN = "warn"
SEV_BLOCK = "block"


@dataclass(frozen=True)
class Finding:
    """One doctor check result."""

    name: str
    severity: str
    deduction: int
    action: str


def examine(repo_root: Path) -> tuple[int, list[Finding], int]:
    """Return (score, findings, exit_code) for the workspace at repo_root."""
    mloop_dir = Path(repo_root) / ".mloop"
    findings: list[Finding] = []

    if not mloop_dir.is_dir():
        findings.append(Finding("skeleton", SEV_BLOCK, 100, "run 'mloop init' to create .mloop/"))
        return 0, findings, 2

    db_path = mloop_dir / "mloop.db"
    store: Store | None = None
    try:
        store = Store(db_path)
    except sqlite3.Error:
        findings.append(
            Finding("database", SEV_BLOCK, 100, "mloop.db is unreadable; restore it or re-init")
        )
        return 0, findings, 2

    try:
        findings.extend(_examine_store(store, mloop_dir))
    finally:
        store.close()

    score = max(0, 100 - sum(f.deduction for f in findings))
    blocking = any(f.severity == SEV_BLOCK for f in findings)
    warnings = any(f.severity == SEV_WARN for f in findings)
    exit_code = 2 if blocking else (1 if warnings else 0)
    return score, findings, exit_code


def _examine_store(store: Store, mloop_dir: Path) -> list[Finding]:
    findings: list[Finding] = []

    # an empty denylist is the shipped init default (F2.7 pattern list may be
    # legitimately empty); only a MISSING safety.yaml is a warning
    if not (mloop_dir / SAFETY_FILE).is_file():
        findings.append(
            Finding("safety", SEV_WARN, 10, f"recreate .mloop/{SAFETY_FILE} (hard denylist missing)")
        )

    evals = store._conn.execute("SELECT eval_id, validity FROM evals ORDER BY eval_id").fetchall()
    if not evals:
        findings.append(
            Finding("evals", SEV_WARN, 5, "no eval exists; build one with 'mloop eval new' (keep gate needs it)")
        )
    for row in evals:
        if row["validity"] == "invalid":
            findings.append(
                Finding(
                    f"eval:{row['eval_id']}",
                    SEV_WARN,
                    15,
                    f"eval {row['eval_id']} is invalid; repair with 'mloop eval repair --reason' or rebind",
                )
            )
        elif row["validity"] == "draft":
            findings.append(
                Finding(
                    f"eval:{row['eval_id']}",
                    SEV_WARN,
                    5,
                    f"eval {row['eval_id']} is unfrozen; run 'mloop eval check' then 'freeze'",
                )
            )

    goals = store.list_goals()
    for goal in goals:
        if goal["status"] == "blocked":
            findings.append(
                Finding(
                    f"goal:{goal['goal_id'][:8]}",
                    SEV_WARN,
                    10,
                    f"goal {goal['goal_id'][:8]} is blocked (breaker); 'mloop goal unblock' or archive",
                )
            )
        elif goal["status"] == "report_only":
            findings.append(
                Finding(
                    f"goal:{goal['goal_id'][:8]}",
                    SEV_WARN,
                    5,
                    f"goal {goal['goal_id'][:8]} is report-only; 'mloop budget raise' to resume",
                )
            )
        if goal["kill_flag"]:
            findings.append(
                Finding(
                    f"killed:{goal['goal_id'][:8]}",
                    SEV_WARN,
                    10,
                    f"goal {goal['goal_id'][:8]} is kill-flagged; 'mloop unhalt' to clear",
                )
            )

    pending = store.pending_approval_count()
    if pending:
        findings.append(
            Finding(
                "approvals",
                SEV_WARN,
                10,
                f"{pending} approval(s) pending; runs refuse until 'mloop approve list' resolves them",
            )
        )

    if store.get_global_flag("kill_flag") == "1":
        findings.append(
            Finding("kill_switch", SEV_WARN, 10, "kill switch is ON; 'mloop unhalt' to allow runs")
        )

    return findings


def top_actions(findings: list[Finding], limit: int = 3) -> list[str]:
    """Top-3 improvement actions, worst deduction first."""
    ranked = sorted(findings, key=lambda f: f.deduction, reverse=True)
    return [f.action for f in ranked[:limit]]


def doctor_payload(repo_root: Path) -> tuple[dict, int]:
    """CLI-facing payload + exit code (one source, two renderings)."""
    score, findings, exit_code = examine(repo_root)
    payload = {
        "score": score,
        "exit_code": exit_code,
        "findings": [f.__dict__ for f in findings],
        "top_actions": top_actions(findings),
    }
    return payload, exit_code


__all__ = ["SEV_BLOCK", "SEV_OK", "SEV_WARN", "Finding", "doctor_payload", "examine", "top_actions"]
