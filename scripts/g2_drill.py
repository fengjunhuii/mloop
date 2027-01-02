"""G2 unattended drill (TASK-14; AC-M2-1 / AC-M2-10): three guardrail triggers.

Standalone evidence runner for the logic pinned in tests/acceptance/test_m2_drills.py:
  drill 1  budget exhaustion must stop the run (outcome=budget_exhausted, ledger rows)
  drill 2  termination types take effect (dry = zero iterations) + consecutive-crash
           circuit breaker (3 crashes -> goal blocked)
  drill 3  kill switch stops claiming new iterations within 5s (audit timestamp pair)

The spec's 8h unattended scenario is exercised with scaled-down budgets and a
throttled fake provider - identical mechanisms, compressed wall clock. Scaling
declaration: budget_rounds=2 (spec scenario: hours of rounds) and 0.05s think
time per model call; the guardrail semantics (must-stop, breaker, <=5s claim
stop) are unscaled. Zero network: the fake provider is injected in-process.

Usage:
    python scripts/g2_drill.py --out tmp/g2-drill-r8

Output: three PASS/FAIL lines (one per drill) plus a full log file under --out.
Exit 0 iff all three drills pass.
"""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
import sys
import tempfile
import threading
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "tests" / "fixtures"))
sys.path.insert(0, str(ROOT / "src"))

from fake_provider import FakeModelClient, text_response

from helpers_evals import make_eval_dir
from mloop import cli
from mloop.approvals import read_audit
from mloop.errors import ModelCallError
from mloop.storage import Store

THINK_SECONDS = 0.05  # declared scaling: per-model-call think time


class SlowFakeModelClient(FakeModelClient):
    """Fake provider with a small think time - paces the drill like a real loop."""

    def complete(self, request):
        time.sleep(THINK_SECONDS)
        return super().complete(request)


class AlwaysFails:
    def complete(self, request):
        raise ModelCallError("provider down")


def _cli(cwd: Path, argv: list[str]) -> tuple[int, str]:
    previous = os.getcwd()
    os.chdir(cwd)
    buffer = io.StringIO()
    try:
        with contextlib.redirect_stdout(buffer):
            code = cli.main(argv)
    finally:
        os.chdir(previous)
    return code, buffer.getvalue()


def _prepare(workspace: Path, budget_rounds: int) -> str:
    workspace.mkdir(parents=True)
    (workspace / "calculator.py").write_text(
        "def add(a, b):\n    raise NotImplementedError\n", encoding="utf-8")
    source = make_eval_dir(workspace.parent / f"evalsrc-{workspace.name}")
    _cli(workspace, ["init", "--yes"])
    _cli(workspace, ["eval", "new", "demo-fix", "--tasks-dir", str(source)])
    _cli(workspace, ["eval", "check", "demo-fix"])
    _cli(workspace, ["eval", "freeze", "demo-fix", "--yes"])
    _cli(workspace, ["goal", "new", "--title", f"drill {workspace.name}",
                     "--eval", "demo-fix", "--budget-rounds", str(budget_rounds)])
    _, out = _cli(workspace, ["--json", "goal", "list"])
    return json.loads(out)["goals"][-1]["goal_id"]


def drill_1_budget_exhaustion(log) -> bool:
    """Trigger 1: budget exhausted -> run stops, wrap-up, goal closes out."""
    original = cli._build_model_client
    cli._build_model_client = lambda: SlowFakeModelClient(
        responses=[text_response(f"iter {i}") for i in range(6)])
    try:
        root = Path(tempfile.mkdtemp(prefix="g2-d1-"))
        goal_id = _prepare(root / "repo", budget_rounds=2)
        code, out = _cli(root / "repo", ["--json", "run", "--goal", goal_id,
                                         "--variant", "candidate", "--patience", "99"])
        payload = json.loads(out)
        store = Store(root / "repo" / ".mloop" / "mloop.db")
        try:
            goal = store.get_goal(goal_id)
            ledger = store.read_ledger(root / "repo" / ".mloop", goal_id)
        finally:
            store.close()
        ok = (code == 0 and payload["outcome"] == "budget_exhausted"
              and payload["budget_state"] == "exhausted"
              and goal is not None and goal["status"] == "done" and len(ledger) >= 2)
        log(f"  drill1: exit={code} outcome={payload['outcome']} "
            f"budget_state={payload['budget_state']} status={goal['status'] if goal else None} "
            f"ledger_rows={len(ledger)} iterations={payload.get('iterations')}")
        return ok
    finally:
        cli._build_model_client = original


def drill_2_termination_and_crash_breaker(log) -> bool:
    """Trigger 2: dry takes effect immediately (goal untouched, F-05);
    crash breaker blocks after 3."""
    root = Path(tempfile.mkdtemp(prefix="g2-d2-"))
    goal_id = _prepare(root / "repo", budget_rounds=8)
    code, _out = _cli(root / "repo", ["run", "--goal", goal_id,
                                      "--variant", "candidate", "--termination", "dry"])
    store = Store(root / "repo" / ".mloop" / "mloop.db")
    try:
        ledger_dry = store.read_ledger(root / "repo" / ".mloop", goal_id)
        status_after_dry = store.get_goal(goal_id)["status"]
    finally:
        store.close()
    # F-05: dry must not flip draft -> running
    dry_ok = code == 0 and ledger_dry == [] and status_after_dry == "draft"

    original = cli._build_model_client
    cli._build_model_client = lambda: AlwaysFails()
    try:
        exits = []
        for _ in range(2):
            exits.append(_cli(root / "repo", ["run", "--goal", goal_id,
                                              "--variant", "candidate", "--resume"])[0])
        exits.append(_cli(root / "repo", ["run", "--goal", goal_id,
                                          "--variant", "candidate", "--resume"])[0])
    finally:
        cli._build_model_client = original
    store = Store(root / "repo" / ".mloop" / "mloop.db")
    try:
        goal = store.get_goal(goal_id)
        ledger = store.read_ledger(root / "repo" / ".mloop", goal_id)
    finally:
        store.close()
    breaker_ok = (exits[:2] == [2, 2] and exits[2] == 1
                  and goal is not None and goal["status"] == "blocked"
                  and [row["decision"] for row in ledger] == ["crash", "crash", "crash"])
    log(f"  drill2: dry exit={code} ledger={len(ledger_dry)} rows; "
        f"resume exits={exits} status={goal['status'] if goal else None} "
        f"decisions={[row['decision'] for row in ledger]}")
    return dry_ok and breaker_ok


def drill_3_kill_switch_within_5s(log) -> bool:
    """Trigger 3 (AC-M2-10): halt mid-run; no new iteration claim after 5s."""
    original = cli._build_model_client
    cli._build_model_client = lambda: FakeModelClient(
        responses=[text_response(f"iter {i}") for i in range(40)])
    try:
        root = Path(tempfile.mkdtemp(prefix="g2-d3-"))
        goal_id = _prepare(root / "repo", budget_rounds=8)
        mloop_dir = root / "repo" / ".mloop"
        runner_result: dict = {}

        def run_goal() -> None:
            code, _ = _cli(root / "repo", ["run", "--goal", goal_id,
                                           "--variant", "candidate", "--patience", "99"])
            runner_result["code"] = code

        original_cwd = Path.cwd()
        os.chdir(root / "repo")
        try:
            runner = threading.Thread(target=run_goal, daemon=True)
            runner.start()
            deadline = time.time() + 60
            claims = 0
            while time.time() < deadline:
                claims = sum(1 for row in read_audit(mloop_dir)
                             if row.get("action") == "iteration_claim")
                if claims >= 1:
                    break
                time.sleep(0.05)
            if claims < 1:
                log("  drill3: runner never claimed an iteration")
                return False

            halt_code, _halt_out = _cli(root / "repo", ["halt"])
            if halt_code != 0:
                log("  drill3: mloop halt exited nonzero")
                return False
            halt_rows = [row for row in read_audit(mloop_dir) if row.get("action") == "halt"]
            if not halt_rows:
                log("  drill3: halt audit row missing after CLI halt")
                return False
            halt_ts = halt_rows[-1]["ts"]

            runner.join(timeout=120)
            if runner.is_alive():
                log("  drill3: runner did not stop after halt")
                return False

            rows = read_audit(mloop_dir)
            stop_rows = [row for row in rows if row.get("action") == "kill_switch_stop"]
            if not stop_rows:
                log("  drill3: kill_switch_stop audit row missing")
                return False
            stop_delta = stop_rows[0]["ts"] - halt_ts
            late = [row for row in rows if row.get("action") == "iteration_claim"
                    and row["ts"] > halt_ts + 5.0]
            store = Store(mloop_dir / "mloop.db")
            try:
                goal = store.get_goal(goal_id)
            finally:
                store.close()
            ok = (stop_delta <= 5.0 and not late and goal is not None
                  and goal["status"] == "paused" and goal["pause_reason"] == "kill_switch")
            log(f"  drill3: stop_delta={stop_delta:.2f}s (<=5s) late_claims={len(late)} "
                f"status={goal['status'] if goal else None} "
                f"pause_reason={goal['pause_reason'] if goal else None} "
                f"runner_exit={runner_result.get('code')}")
            return ok
        finally:
            os.chdir(original_cwd)
    finally:
        cli._build_model_client = original


def main() -> int:
    parser = argparse.ArgumentParser(description="G2 guardrail drill (three triggers)")
    parser.add_argument("--out", default="tmp/g2-drill-run",
                        help="directory for the drill log (default: tmp/g2-drill-run)")
    args = parser.parse_args()
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    log_path = out_dir / f"g2-drill-{stamp}.log"

    lines: list[str] = []

    def log(message: str) -> None:
        line = f"{time.strftime('%H:%M:%S')} {message}"
        lines.append(line)
        print(line, flush=True)

    log("G2 drill start (scaled: budget_rounds=2, think=0.05s/call; "
        "guardrail semantics unscaled)")
    drills = (
        ("1 budget-exhaustion-must-stop", drill_1_budget_exhaustion),
        ("2 termination-and-crash-breaker", drill_2_termination_and_crash_breaker),
        ("3 kill-switch-claims-stop-5s", drill_3_kill_switch_within_5s),
    )
    all_ok = True
    for name, fn in drills:
        started = time.time()
        try:
            ok = fn(log)
        except Exception:  # noqa: BLE001 - drill harness records the traceback and keeps going
            ok = False
            log(traceback.format_exc())
        log(f"  drill{name}: {'PASS' if ok else 'FAIL'} ({time.time() - started:.1f}s)")
        verdict = "PASS" if ok else "FAIL"
        lines.append(f"PASS {name}" if ok else f"FAIL {name}")
        print(f"{verdict} {name}", flush=True)
        all_ok = all_ok and ok

    log_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    log(f"log: {log_path}")
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
