"""Mutation: snapshot-failure outcome mapping (review F-1 fix).

EVALUATOR_ERROR -> RUNTIME_FAILURE in the copytree OSError branch must turn
the new regression test red. Byte-level read/write only.
"""
import hashlib
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
RUNNER = REPO / "src" / "mloop" / "evals" / "runner.py"

TARGET = (
    b'outcome=TrialOutcome.EVALUATOR_ERROR,\n'
    b'                    detail=f"workspace snapshot failed: {error}",'
)
MUTATED = TARGET.replace(b"EVALUATOR_ERROR", b"RUNTIME_FAILURE")


def run_pytest(tag: str) -> int:
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "tests/test_judge_sandbox.py::test_snapshot_copytree_failure_maps_to_evaluator_error", "-q"],
        cwd=REPO, capture_output=True, text=True,
    )
    out = (proc.stdout or "") + (proc.stderr or "")
    (REPO / "tmp" / f"mutation-m5-t6-snapmap-{tag}.log").write_text(out, encoding="utf-8")
    return proc.returncode


orig = RUNNER.read_bytes()
orig_sha = hashlib.sha256(orig).hexdigest()
count = orig.count(TARGET)
assert count == 1, f"mutation target must appear exactly once, found {count}"

baseline_rc = run_pytest("baseline")
print(f"baseline exit={baseline_rc} (expect 0)")

try:
    RUNNER.write_bytes(orig.replace(TARGET, MUTATED))
    red_rc = run_pytest("red")
    print(f"red exit={red_rc} (expect non-zero)")
finally:
    RUNNER.write_bytes(orig)

restored_sha = hashlib.sha256(RUNNER.read_bytes()).hexdigest()
assert restored_sha == orig_sha, f"RESTORE MISMATCH: {restored_sha} != {orig_sha}"
print(f"restore byte-identical sha256={restored_sha[:12]}")

restored_rc = run_pytest("restored")
print(f"restored exit={restored_rc} (expect 0)")

ok = baseline_rc == 0 and red_rc != 0 and restored_rc == 0
print(f"triple verdict: {'GREEN-RED-GREEN OK' if ok else 'UNEXPECTED SHAPE'}")
sys.exit(0 if ok else 1)
