"""rw6 mutation triads: robust_rmtree retry family + judge bytecode env pin.

Reads/writes files by bytes (line-ending preserving, r10 pitfall 13). Logs the
pytest readouts to tmp/mutation-rw6-*.log (baseline / red / restore per target)
and verifies byte-identical restore.
"""

from __future__ import annotations

import hashlib
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
CHECKS = REPO / "src" / "mloop" / "evals" / "checks.py"
RUNNER = REPO / "src" / "mloop" / "evals" / "runner.py"


def pytest_run(select: list[str], log_name: str) -> int:
    result = subprocess.run(
        [sys.executable, "-m", "pytest", *select, "-q", "--no-header"],
        cwd=REPO, capture_output=True, text=True, check=False,
    )
    tail = result.stdout.strip().splitlines()[-6:]
    (REPO / "tmp" / log_name).write_text("\n".join(tail) + f"\nexit={result.returncode}\n", encoding="utf-8")
    print(f"[{log_name}] {tail[-1]} exit={result.returncode}", flush=True)
    return result.returncode


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:16]


def main() -> int:
    ok = True

    checks_before = digest(CHECKS)
    pytest_run(["tests/test_evals_checks.py", "-k", "robust_rmtree"], "mutation-rw6-rmtree-baseline.log")
    original = CHECKS.read_bytes()
    mutated = original.replace(
        b"_TRANSIENT_WINERRORS = frozenset({5, 32, 145})",
        b"_TRANSIENT_WINERRORS = frozenset()  # MUTATED",
    ).replace(
        b"_TRANSIENT_ERRNOS = frozenset({errno.EBUSY, errno.ENOTEMPTY})",
        b"_TRANSIENT_ERRNOS = frozenset()  # MUTATED",
    )
    assert mutated != original, "checks mutation did not apply"
    CHECKS.write_bytes(mutated)
    red = pytest_run(["tests/test_evals_checks.py", "-k", "robust_rmtree"], "mutation-rw6-rmtree-red.log")
    ok &= red != 0
    CHECKS.write_bytes(original)
    assert digest(CHECKS) == checks_before, "checks restore mismatch"
    pytest_run(["tests/test_evals_checks.py", "-k", "robust_rmtree"], "mutation-rw6-rmtree-restore.log")

    runner_before = digest(RUNNER)
    pytest_run(
        ["tests/test_evals_runner.py::test_b1_judge_runs_with_bytecode_disabled_and_workspace_stays_clean"],
        "mutation-rw6-judgeenv2-baseline.log",
    )
    original = RUNNER.read_bytes()
    mutated = original.replace(b'PYTHONDONTWRITEBYTECODE="1"', b'PYTHONDONTWRITEBYTECODE="0"')
    assert mutated != original, "runner mutation did not apply"
    RUNNER.write_bytes(mutated)
    red = pytest_run(
        ["tests/test_evals_runner.py::test_b1_judge_runs_with_bytecode_disabled_and_workspace_stays_clean"],
        "mutation-rw6-judgeenv2-red.log",
    )
    ok &= red != 0
    RUNNER.write_bytes(original)
    assert digest(RUNNER) == runner_before, "runner restore mismatch"
    pytest_run(
        ["tests/test_evals_runner.py::test_b1_judge_runs_with_bytecode_disabled_and_workspace_stays_clean"],
        "mutation-rw6-judgeenv2-restore.log",
    )

    print("MUTATION-TRIADS:", "OK (both red legs red, restores byte-identical)" if ok else "INCOMPLETE")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
