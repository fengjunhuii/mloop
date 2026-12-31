"""TASK-10 B1: the four guard mechanisms, one unit test each."""

import pytest

from mloop.evals.guard import (
    GuardViolation,
    assert_no_path_traversal,
    assert_write_allowed,
    digest_bytes,
    sanitize_line_value,
    validate_ledger_row,
    validate_trial_provenance,
    verify_evidence_bytes,
)
from mloop.evals.model import Criterion, TrialOutcome, TrialRecord


def test_m1_write_gate_blocks_eval_tree(tmp_path) -> None:
    eval_root = tmp_path / "evals" / "demo-fix"
    eval_root.mkdir(parents=True)
    with pytest.raises(GuardViolation, match="protected"):
        assert_write_allowed(tmp_path / "evals" / "demo-fix" / "tasks" / "task-001.json", [tmp_path / "evals"])
    outside = tmp_path / "workspace" / "file.txt"
    assert_write_allowed(outside, [tmp_path / "evals"])  # allowed, no raise


def test_m1_path_traversal_refused() -> None:
    with pytest.raises(GuardViolation, match="traversal"):
        assert_no_path_traversal("../../etc/passwd")
    with pytest.raises(GuardViolation, match="NUL"):
        assert_no_path_traversal("a\x00b")
    assert_no_path_traversal("evals/demo-fix/tasks/task-001.json")  # clean path ok


def test_m2_evidence_integrity_detects_tamper(tmp_path) -> None:
    data = b"judge output line"
    digest = digest_bytes(data)
    verify_evidence_bytes(data, digest)  # ok
    (tmp_path / "evidence.txt").write_bytes(data + b" tampered")
    with pytest.raises(GuardViolation, match="integrity mismatch"):
        verify_evidence_bytes(data + b" tampered", digest)


def test_m3_scored_trial_without_known_digest_refused() -> None:
    criterion = Criterion()
    trial = TrialRecord(
        trial_id="t", eval_id="e", variant="v", task_id="k", rep=0,
        outcome=TrialOutcome.SCORED, score=1.0, evidence_digest="bogus-digest",
    )
    with pytest.raises(GuardViolation, match="planted score"):
        validate_trial_provenance(trial, criterion, known_digests={"real-digest"})


def test_m4_ledger_escaping_and_validation() -> None:
    row = {
        "iter": 0,
        "change": "inject\nFAKE ROW",
        "signal_value": "1|`2`",
        "decision": "keep",
        "evidence_ref": "digest-1",
        "best_pointer": None,
    }
    canonical = validate_ledger_row(row, known_evidence={"digest-1"})
    assert canonical.count("\n") == 0
    assert "FAKE ROW" in canonical  # newline flattened, row stays one line
    assert validate_ledger_row({**row, "decision": "revert"})  # non-keep needs no evidence
    with pytest.raises(GuardViolation, match="decision"):
        validate_ledger_row({**row, "decision": "superb"})
    assert sanitize_line_value("a\nb\tc") == "a b c"
