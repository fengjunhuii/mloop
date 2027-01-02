"""TASK-6 byte-safe mutation verification for M6 review fixes (F-1 wire dedup & F-2 down-threshold).

Reads/writes raw bytes so LF line endings are preserved verbatim on Windows,
and asserts restored SHA-256 equals baseline SHA-256 after each probe.
"""

from __future__ import annotations

import hashlib
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TMP = ROOT / "tmp"


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _run_pytest(test_target: str, log_path: Path) -> int:
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", test_target],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    body = proc.stdout + ("\n--- STDERR ---\n" + proc.stderr if proc.stderr else "") + f"\nEXIT={proc.returncode}\n"
    log_path.write_text(body, encoding="utf-8", newline="\n")
    return proc.returncode


def _probe(
    name: str,
    rel_file: str,
    old_bytes: bytes,
    new_bytes: bytes,
    test_target: str,
) -> None:
    target = ROOT / rel_file
    original = target.read_bytes()
    eol = b"\r\n" if b"\r\n" in original else b"\n"
    old_bytes = old_bytes.replace(b"\n", eol)
    new_bytes = new_bytes.replace(b"\n", eol)
    if original.count(old_bytes) != 1:
        raise RuntimeError(f"{name}: anchor matched {original.count(old_bytes)} times in {rel_file}")
    base_hash = hashlib.sha256(original).hexdigest()

    base_log = TMP / f"m6-t6-mutation-{name}-baseline.log"
    red_log = TMP / f"m6-t6-mutation-{name}-red.log"
    restored_log = TMP / f"m6-t6-mutation-{name}-restored.log"

    rc_base = _run_pytest(test_target, base_log)
    if rc_base != 0:
        raise RuntimeError(f"{name}: baseline failed with exit {rc_base}")

    mutated = original.replace(old_bytes, new_bytes, 1)
    try:
        target.write_bytes(mutated)
        rc_red = _run_pytest(test_target, red_log)
        if rc_red == 0:
            raise RuntimeError(f"{name}: mutant SURVIVED (exit 0)!")
    finally:
        target.write_bytes(original)

    restored_hash = _sha256(target)
    if restored_hash != base_hash:
        raise RuntimeError(f"{name}: restored hash mismatch {restored_hash} != {base_hash}")

    rc_restored = _run_pytest(test_target, restored_log)
    if rc_restored != 0:
        raise RuntimeError(f"{name}: restored run failed with exit {rc_restored}")

    print(f"[OK] {name}: baseline=0 -> red={rc_red} -> restored=0 (sha256={restored_hash[:12]})")


def main() -> int:
    _probe(
        name="wire-dedup",
        rel_file="src/mloop/loop.py",
        old_bytes=b"                if isinstance(part, ToolCallPart):\n                    if part.id in seen_call_ids:\n                        continue\n",
        new_bytes=b"                if isinstance(part, ToolCallPart):\n                    if False and part.id in seen_call_ids:\n                        continue\n",
        test_target="tests/test_loop_dedup.py",
    )
    _probe(
        name="down-thresh",
        rel_file="src/mloop/budget.py",
        old_bytes=b'reached = best_score <= p.threshold if p.direction == "down" else best_score >= p.threshold',
        new_bytes=b'reached = best_score <= p.threshold if False else best_score >= p.threshold',
        test_target="tests/test_templates_workspace.py",
    )
    _probe(
        name="verdict-level",
        rel_file="src/mloop/evals/stats.py",
        old_bytes=b'    elif warning:\n        verdict_level = VERDICT_LEANING\n',
        new_bytes=b'    elif False and warning:\n        verdict_level = VERDICT_LEANING\n',
        test_target="tests/test_evals_stats.py",
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
