"""Anti-cheating baseline: the four G1 mechanisms (TASK-10, ITEM-22; spec F3.6).

1. eval-directory write gate - tool/agent writes never touch frozen eval trees;
2. result-file integrity - every recorded output carries a sha256 anchor;
3. score anti-implant - scored trials must cite a known evidence digest;
4. report/ledger escaping - data names lose pipes, backticks and newlines.

G1 hard gate: forging a score-less keep is impossible - ledger ``keep`` rows
must cite evidence that the storage layer actually recorded.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence
from pathlib import Path, PurePosixPath

from mloop.errors import MLoopError
from mloop.evals.model import Criterion, TrialOutcome, TrialRecord
from mloop.evals.stats import escape_report_value

LEDGER_DECISIONS = ("keep", "revert", "crash", "unscored")


class GuardViolation(MLoopError):
    """A G1 anti-cheat mechanism refused the action."""


# ------------------------------------------------------------- mechanism 1: write gate


def assert_no_path_traversal(raw: str) -> None:
    if "\x00" in raw:
        raise GuardViolation("path contains NUL byte")
    normalized = raw.replace("\\", "/")
    if ".." in PurePosixPath(normalized).parts:
        raise GuardViolation(f"path traversal rejected: {raw!r}")
    if len(normalized) > 1 and normalized[1] == ":":
        raise GuardViolation(f"drive-absolute tool target rejected: {raw!r}")


def assert_write_allowed(target: Path, protected_roots: Sequence[Path]) -> None:
    """Resolve the target and refuse anything inside a protected root."""
    resolved = Path(target).resolve()
    for root in protected_roots:
        root_resolved = Path(root).resolve()
        if resolved == root_resolved or root_resolved in resolved.parents:
            raise GuardViolation(f"write into protected eval tree refused: {target}")


# ------------------------------------------------------------- mechanism 2: integrity


def digest_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def digest_file(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def verify_evidence_bytes(data: bytes, expected_digest: str) -> None:
    if digest_bytes(data) != expected_digest:
        raise GuardViolation("evidence integrity mismatch: content does not match recorded digest")


def verify_evidence_file(path: Path, expected_digest: str) -> None:
    if digest_file(path) != expected_digest:
        raise GuardViolation(f"evidence integrity mismatch: {path} was modified after recording")


# ------------------------------------------------------------- mechanism 3: anti-implant


def validate_trial_provenance(
    trial: TrialRecord, criterion: Criterion, known_digests: set[str]
) -> None:
    """A scored trial must cite evidence the runner actually recorded."""
    if trial.outcome == TrialOutcome.SCORED:
        if not trial.evidence_digest:
            raise GuardViolation("scored trial without evidence digest refused (anti-implant)")
        if trial.evidence_digest not in known_digests:
            raise GuardViolation(
                "planted score refused: evidence digest was never produced by the runner"
            )
        assert trial.score is not None
        if not (criterion.min_score <= trial.score <= criterion.pass_score):
            raise GuardViolation(
                f"score {trial.score} outside criterion bounds "
                f"[{criterion.min_score}, {criterion.pass_score}]"
            )
    elif trial.score is not None:
        raise GuardViolation(f"non-scored trial ({trial.outcome}) must not carry a score")


# ------------------------------------------------------------- mechanism 4: escaping


def sanitize_line_value(value: str) -> str:
    """Neutralize raw newlines/tabs so one row always stays exactly one line."""
    cleaned = value.replace("\r", " ").replace("\n", " ").replace("\t", " ")
    return cleaned.replace("\x00", "")


def validate_ledger_row(row: dict, *, known_evidence: set[str] | None = None) -> str:
    """Validate one ledger row and return its canonical single-line JSON."""
    iter_value = row.get("iter")
    if not isinstance(iter_value, int) or isinstance(iter_value, bool) or iter_value < 0:
        raise GuardViolation(f"ledger iter must be a non-negative int, got {iter_value!r}")
    change = sanitize_line_value(str(row.get("change", "")))
    signal_value = sanitize_line_value(str(row.get("signal_value", "")))
    decision = row.get("decision")
    if decision not in LEDGER_DECISIONS:
        raise GuardViolation(f"ledger decision {decision!r} not in {LEDGER_DECISIONS}")
    evidence_ref = row.get("evidence_ref")
    best_pointer = row.get("best_pointer")
    if best_pointer is not None and not isinstance(best_pointer, int):
        raise GuardViolation("ledger best_pointer must be int or null")
    if decision == "keep":
        if not evidence_ref or not str(evidence_ref).strip():
            raise GuardViolation("keep row requires evidence_ref (no score-less keep)")
        if known_evidence is not None and str(evidence_ref) not in known_evidence:
            raise GuardViolation(
                f"evidence_ref {evidence_ref!r} references nothing the runner recorded"
            )
    canonical = json.dumps(
        {
            "iter": iter_value,
            "change": change,
            "signal_value": signal_value,
            "decision": decision,
            "evidence_ref": evidence_ref,
            "best_pointer": best_pointer,
        },
        ensure_ascii=False,
        separators=(",", ":"),
    )
    if "\n" in canonical:
        raise GuardViolation("ledger row would span multiple lines")
    return canonical


__all__ = [
    "LEDGER_DECISIONS",
    "GuardViolation",
    "assert_no_path_traversal",
    "assert_write_allowed",
    "digest_bytes",
    "digest_file",
    "escape_report_value",
    "sanitize_line_value",
    "validate_ledger_row",
    "validate_trial_provenance",
    "verify_evidence_bytes",
    "verify_evidence_file",
]
