"""TASK-13 mutation spot-check: validate_template termination check removed -> test red.

Readings (baseline green / mutant red / restore green) must all land in the log
next to this script; the mutated file backup sits alongside as assets-init.py.bak.
"""

from pathlib import Path
import subprocess

REPO = Path(__file__).resolve().parents[2]
target = REPO / "src/mloop/assets/__init__.py"
backup = Path(__file__).resolve().parent / "assets-init.py.bak"

if not backup.exists():
    backup.write_bytes(target.read_bytes())


def run_gate_tests() -> int:
    result = subprocess.run(
        ["python", "-m", "pytest", "-q", "tests/test_template.py"],
        cwd=REPO, capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    tail = result.stdout.strip().splitlines()[-1] if result.stdout.strip() else ""
    print(f"exit={result.returncode} :: {tail}")
    return result.returncode


print("=== baseline (expect green) ===")
baseline = run_gate_tests()

print("=== mutant: termination check removed (expect red) ===")
original = backup.read_text(encoding="utf-8")
needle = "    if spec.termination is None:\n        missing.append(\"termination\")\n"
mutated = original.replace(needle, "")
assert mutated != original, "mutation did not apply"
target.write_text(mutated, encoding="utf-8")
mutant = run_gate_tests()

print("=== restore (expect green) ===")
target.write_bytes(backup.read_bytes())
restore = run_gate_tests()

print(f"READINGS baseline={baseline} mutant={mutant} restore={restore}")
assert baseline == 0 and mutant != 0 and restore == 0, "mutation check failed"
print("MUTATION OK: green / red / green")
