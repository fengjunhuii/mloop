"""TASK-6 mutation: init wizard gate constant-false (m5-t1 initdef).

Byte-level read/write only (lesson from 1f6c473: text-mode write_text
translates newlines on autocrlf=false + LF repo files).
Runs the wizard test file at three states: baseline / mutated red / restored.
Restores original bytes from memory and asserts sha256 equality.
"""
import hashlib
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
CLI = REPO / "src" / "mloop" / "cli.py"
TMP = REPO / "tmp"

TARGET = b'wizard = not getattr(args, "yes", False) and sys.stdin.isatty()'
MUTATED = b'wizard = False  # MUTATION constant-false (m5-t1 initdef)'


def run_pytest(tag: str) -> int:
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "tests/test_init_wizard.py", "-q"],
        cwd=REPO, capture_output=True, text=True,
    )
    out = (proc.stdout or "") + (proc.stderr or "")
    (TMP / f"mutation-m5-t1-initdef-{tag}.log").write_text(out, encoding="utf-8")
    return proc.returncode


orig = CLI.read_bytes()
orig_sha = hashlib.sha256(orig).hexdigest()
count = orig.count(TARGET)
assert count == 1, f"mutation target must appear exactly once, found {count}"

baseline_rc = run_pytest("baseline")
print(f"baseline exit={baseline_rc} (expect 0)")

try:
    CLI.write_bytes(orig.replace(TARGET, MUTATED))
    red_rc = run_pytest("red")
    print(f"red exit={red_rc} (expect non-zero)")
finally:
    CLI.write_bytes(orig)

restored_sha = hashlib.sha256(CLI.read_bytes()).hexdigest()
assert restored_sha == orig_sha, f"RESTORE MISMATCH: {restored_sha} != {orig_sha}"
print(f"restore byte-identical sha256={restored_sha[:12]}")

restored_rc = run_pytest("restored")
print(f"restored exit={restored_rc} (expect 0)")

ok = baseline_rc == 0 and red_rc != 0 and restored_rc == 0
print(f"triple verdict: baseline=0/{baseline_rc} red!=0/{red_rc} restored=0/{restored_rc} -> {'GREEN-RED-GREEN OK' if ok else 'UNEXPECTED SHAPE'}")
sys.exit(0 if ok else 1)
