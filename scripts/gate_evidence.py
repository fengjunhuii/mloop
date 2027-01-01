"""Gate evidence ledger (M3 close, per dev-loop quality-gates protocol).

Record one line per gate/smoke run, then verify before acceptance packaging:
claimed-green-but-evidence-red (or missing/stale) fails closed with exit 1.

    python scripts/gate_evidence.py record --step gate --cmd "python scripts/gate.py" --exit 0
    python scripts/gate_evidence.py verify --step gate --require [--max-age-hours 12]
    python scripts/gate_evidence.py verify --all --require

Evidence lives in .harness/gate-logs/<step>.json (one file per step, latest
run wins; failing runs are recorded too - verify only passes on exit==0).
"""

from __future__ import annotations

import argparse
import json
import socket
import sys
import time
from pathlib import Path

EVIDENCE_DIR = Path(__file__).resolve().parents[1] / ".harness" / "gate-logs"
DEFAULT_MAX_AGE_HOURS = 12.0


def _evidence_path(step: str) -> Path:
    return EVIDENCE_DIR / f"{step}.json"


def record(step: str, cmd: str, exit_code: int) -> Path:
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    payload = {
        "step": step,
        "cmd": cmd,
        "exit": int(exit_code),
        "ts": time.time(),
        "ts_iso": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "host": socket.gethostname(),
    }
    path = _evidence_path(step)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    verdict = "GREEN" if exit_code == 0 else f"RED(exit={exit_code})"
    print(f"evidence recorded: {path} [{verdict}]")
    return path


def verify(step: str, max_age_hours: float) -> tuple[bool, str]:
    path = _evidence_path(step)
    if not path.is_file():
        return False, f"{step}: no evidence file at {path}"
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        return False, f"{step}: evidence unreadable ({error})"
    age_hours = (time.time() - float(payload.get("ts", 0))) / 3600.0
    if payload.get("exit") != 0:
        return False, f"{step}: evidence is RED (exit={payload.get('exit')}, cmd={payload.get('cmd')!r})"
    if age_hours > max_age_hours:
        return False, f"{step}: evidence stale ({age_hours:.1f}h old > {max_age_hours}h)"
    return True, f"{step}: GREEN and fresh ({age_hours:.2f}h old, cmd={payload.get('cmd')!r})"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    record_parser = sub.add_parser("record", help="record a gate run outcome")
    record_parser.add_argument("--step", required=True)
    record_parser.add_argument("--cmd", required=True)
    record_parser.add_argument("--exit", type=int, required=True)
    verify_parser = sub.add_parser("verify", help="fail-closed check of recorded evidence")
    verify_parser.add_argument("--step")
    verify_parser.add_argument("--all", action="store_true")
    verify_parser.add_argument("--require", action="store_true")
    verify_parser.add_argument("--max-age-hours", type=float, default=DEFAULT_MAX_AGE_HOURS)
    args = parser.parse_args()

    if args.action == "record":
        record(args.step, args.cmd, args.exit)
        return 0

    steps = (
        sorted(path.stem for path in EVIDENCE_DIR.glob("*.json"))
        if args.all
        else [args.step]
    )
    if not args.all and not args.step:
        parser.error("verify needs --step STEP or --all")
    failures: list[str] = []
    for step in steps:
        ok, detail = verify(step, args.max_age_hours)
        print(f"  {'OK ' if ok else 'BAD'} {detail}")
        if not ok:
            failures.append(detail)
    if failures and args.require:
        print(f"evidence verify FAILED: {len(failures)} bad of {len(steps)}")
        return 1
    print(f"evidence verify passed: {len(steps) - len(failures)}/{len(steps)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
