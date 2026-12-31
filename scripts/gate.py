"""Single quality-gate entry. Local and CI must run this same script (profile.gate)."""

import subprocess
import sys

STEPS = [
    ("pytest", [sys.executable, "-m", "pytest", "-q"]),
    ("ruff", [sys.executable, "-m", "ruff", "check", "src", "tests", "scripts"]),
    ("mypy", [sys.executable, "-m", "mypy"]),
]


def main() -> int:
    failures = []
    for name, cmd in STEPS:
        print(f"=== gate: {name} ===", flush=True)
        result = subprocess.run(cmd, check=False)
        if result.returncode != 0:
            failures.append(name)
    if failures:
        print(f"gate FAILED: {', '.join(failures)}")
        return 1
    print("gate PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
