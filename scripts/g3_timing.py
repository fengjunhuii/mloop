"""G3 timing drill (TASK-15; AC-M2-2): clean install to first compare report.

Clean venv -> pip install (offline: --no-index --no-build-isolation, zero
runtime deps) -> init -> eval new -> check -> freeze -> goal new -> run
baseline + candidate -> compare. The demo flow is the AC-M1-6 sequence run
under the freshly installed package (the launcher asserts mloop was imported
from the venv's site-packages, not the source tree), with the offline fake
provider injected in-process per D-6: G3's yardstick is the install + build +
first-report chain, not model latency.

Usage:
    python scripts/g3_timing.py --out tmp/g3-timing-r8

Output: one line ``G3 <phase>=<s>... total=<s>s <=1800s: yes/no`` plus a log
file under --out. Exit 0 iff total <= 30 minutes and every step exited 0.
The Ubuntu CI leg of AC-M2-2 runs with the row-1 CI billing blocker and is
registered as blocked, not substituted by this Windows reading.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

LAUNCHER = """
import json, shutil, sys, time
from pathlib import Path

repo = Path(sys.argv[1])
workspace = Path(sys.argv[2])
expected_prefix = sys.argv[3]
sys.path.insert(0, str(repo / "tests" / "fixtures"))

import mloop
assert mloop.__file__.startswith(expected_prefix), (
    f"mloop imported from {mloop.__file__}, not the venv install - timing invalid")

from fake_provider import FakeModelClient
from mloop.llm.types import LLMResponse, StopReason
from mloop.messages import TextPart, ToolCallPart
from mloop.types import TokenUsage

from mloop import cli

DEMO = repo / "tests" / "fixtures" / "demo-repo"
GOOD_SOLUTION = (DEMO / "eval-source" / "reference" / "calculator.py").read_text(encoding="utf-8")


def _tool_call() -> LLMResponse:
    return LLMResponse(
        parts=(ToolCallPart(id="c1", name="write_file", arguments={
            "path": "calculator.py", "content": GOOD_SOLUTION}),),
        stop_reason=StopReason.TOOL_USE,
        usage=TokenUsage(input_tokens=10, output_tokens=5),
    )


def _text(text: str) -> LLMResponse:
    return LLMResponse(
        parts=(TextPart(text),), stop_reason=StopReason.END_TURN,
        usage=TokenUsage(input_tokens=3, output_tokens=2),
    )


def step(name, argv, expect=0):
    started = time.time()
    code = cli.main(argv)
    dt = time.time() - started
    print(f"    {name}: exit={code} {dt:.2f}s", flush=True)
    if code != expect:
        sys.exit(f"step {name} exited {code}, expected {expect}")

shutil.copytree(DEMO, workspace, ignore=shutil.ignore_patterns("snapshot", "__pycache__"))
import os
os.chdir(workspace)

step("init", ["init", "--yes"])
step("eval-new", ["eval", "new", "demo-fix", "--tasks-dir", str(workspace / "eval-source")])
step("eval-check", ["eval", "check", "demo-fix"])
step("eval-freeze", ["eval", "freeze", "demo-fix", "--yes"])

import contextlib, io
buffer = io.StringIO()
with contextlib.redirect_stdout(buffer):
    cli.main(["--json", "goal", "new", "--title", "g3 timing", "--eval", "demo-fix",
              "--budget-rounds", "3"])
goal_id = json.loads(buffer.getvalue())["goal_id"]

cli._build_model_client = lambda: FakeModelClient(responses=[_text("nothing to do")] * 6)
step("run-baseline", ["run", "--goal", goal_id, "--variant", "baseline", "--patience", "2"])

cli._build_model_client = lambda: FakeModelClient(
    responses=[_tool_call(), _text("fix applied"), _text("hold"), _text("hold"), _text("hold")])
step("run-candidate", ["run", "--goal", goal_id, "--variant", "candidate", "--patience", "2"])

step("compare", ["--json", "compare", f"goal:{goal_id}", "baseline", "candidate"])
step("status", ["status"])
"""


def _run(cmd: list[str], log) -> float:
    log(f"  $ {' '.join(cmd)}")
    started = time.time()
    result = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace", check=False)
    elapsed = time.time() - started
    tail = (result.stdout or "").strip().splitlines()[-8:]
    for line in tail:
        log(f"    {line}")
    if result.returncode != 0:
        for line in (result.stderr or "").strip().splitlines()[-15:]:
            log(f"    [stderr] {line}")
        raise SystemExit(f"step failed ({result.returncode}): {' '.join(cmd)}")
    return elapsed


def main() -> int:
    parser = argparse.ArgumentParser(description="G3 timing: install -> first compare report")
    parser.add_argument("--out", default="tmp/g3-timing-run",
                        help="directory for logs, venv and workspace (default: tmp/g3-timing-run)")
    parser.add_argument("--keep", action="store_true", help="keep the venv and workspace")
    args = parser.parse_args()
    out_dir = Path(args.out).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    log_path = out_dir / f"g3-timing-{stamp}.log"
    lines: list[str] = []

    def log(message: str) -> None:
        lines.append(message)
        print(message, flush=True)

    total_started = time.time()
    log(f"G3 timing start ({sys.version.split()[0]} on {sys.platform}); "
        f"offline install (--no-index --no-build-isolation), fake-provider flow (D-6)")

    t_venv = _run([sys.executable, "-m", "venv", "--system-site-packages",
                   str(out_dir / "venv")], log)
    log(f"  venv: {t_venv:.1f}s")
    t_install = _run([str(out_dir / "venv" / "Scripts" / "python.exe"), "-m", "pip", "install",
                      "--no-index", "--no-build-isolation", "--no-deps", str(ROOT)], log)
    log(f"  pip install: {t_install:.1f}s")

    t_flow_started = time.time()
    site_packages = str((out_dir / "venv" / "Lib" / "site-packages").resolve())
    flow = subprocess.run(
        [str(out_dir / "venv" / "Scripts" / "python.exe"), "-c", LAUNCHER,
         str(ROOT), str(out_dir / "workspace"), site_packages],
        capture_output=True, text=True, encoding="utf-8", errors="replace", check=False)
    for line in (flow.stdout or "").strip().splitlines():
        log(f"    {line}")
    if flow.returncode != 0:
        for line in (flow.stderr or "").strip().splitlines()[-20:]:
            log(f"    [stderr] {line}")
        log_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        log(f"log: {log_path}")
        return 1
    t_flow = time.time() - t_flow_started
    log(f"  demo flow to first compare report: {t_flow:.1f}s")

    total = time.time() - total_started
    verdict = "yes" if total <= 1800 else "no"
    reading = (f"G3 venv={t_venv:.1f}s install={t_install:.1f}s flow={t_flow:.1f}s "
               f"total={total:.1f}s <=1800s: {verdict}")
    log(reading)
    log_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    log(f"log: {log_path}")

    if not args.keep:
        for name in ("venv", "workspace"):
            target = out_dir / name
            if target.exists():
                subprocess.run(["cmd", "/c", "rmdir", "/s", "/q", str(target)], check=False)
    return 0 if verdict == "yes" else 1


if __name__ == "__main__":
    sys.exit(main())
