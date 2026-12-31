"""TASK-14 mutation spot-check: compare_variants drift condition disabled
(``if sa != sb:`` -> never true) -> the demo-repo end-to-end drift assertion
goes red. Baseline green / mutant red / restore green, readings in the log
next to this script; mutated file backup alongside as stats.py.bak.
"""

from pathlib import Path
import subprocess

REPO = Path(__file__).resolve().parents[2]
target = REPO / "src/mloop/evals/stats.py"
backup = Path(__file__).resolve().parent / "stats.py.bak"

if not backup.exists():
    backup.write_bytes(target.read_bytes())


def run_e2e() -> int:
    result = subprocess.run(
        ["python", "-m", "pytest", "-q", "tests/acceptance/test_m1_end_to_end.py"],
        cwd=REPO, capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    tail = result.stdout.strip().splitlines()[-1] if result.stdout.strip() else ""
    print(f"exit={result.returncode} :: {tail}")
    return result.returncode


print("=== baseline (expect green) ===")
baseline = run_e2e()

print("=== mutant: drift condition disabled (expect red) ===")
original = backup.read_text(encoding="utf-8")
needle = "        if sa != sb:\n"
mutated = original.replace(needle, "        if False:\n")
assert mutated != original, "mutation did not apply"
target.write_text(mutated, encoding="utf-8")
mutant = run_e2e()

print("=== restore (expect green) ===")
target.write_bytes(backup.read_bytes())
restore = run_e2e()

print(f"READINGS baseline={baseline} mutant={mutant} restore={restore}")
assert baseline == 0 and mutant != 0 and restore == 0, "mutation check failed"
print("MUTATION OK: green / red / green")
