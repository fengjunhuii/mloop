"""M3 real-run smoke (profile.run_smoke): board + MCP live on this machine.

Builds a fixture workspace in %TEMP% (demo-repo + frozen eval + a scripted
2-iteration run + compare), then:
  1. launches `mloop board --port 7737` as a real subprocess (the authorized
     verification port, loopback-only), polls /healthz to 200, hits every GET
     endpoint family, kills the process and asserts the port is released;
  2. drives `python -m mloop.mcp` over real stdio: initialize -> tools/list
     (exactly 3 read-only tools) -> tools/call on all three.

Run from anywhere: `python -I scripts/m3_smoke.py`.
"""

import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
DEMO_REPO = REPO / "tests" / "fixtures" / "demo-repo"
SRC = REPO / "src"

BOARD_PORT = 7737  # D-4 / authorization: verification server ports = [7737]
results: list[tuple[str, bool]] = []


def check(label: str, ok: bool, detail: str = "") -> None:
    results.append((label, ok))
    print(f"  {'OK ' if ok else 'BAD'} {label}{' :: ' + detail if detail else ''}")


def _child_python(argv_tail: list[str], cwd: Path) -> list[str]:
    """Interpreter line that can import mloop from a dev checkout."""
    code = f"import sys; sys.path.insert(0, r'{SRC}'); {argv_tail[0]}"
    return [sys.executable, "-c", code, *argv_tail[1:]]


def _get(url: str, timeout: float = 10) -> tuple[int, str]:
    try:
        with urllib.request.urlopen(url, timeout=timeout) as response:
            return response.status, response.read().decode("utf-8")
    except urllib.error.HTTPError as error:
        return error.code, error.read().decode("utf-8")


def _build_workspace() -> tuple[Path, str]:
    sys.path.insert(0, str(SRC))
    sys.path.insert(0, str(REPO / "tests" / "fixtures"))
    from fake_provider import FakeModelClient

    from mloop import cli
    from mloop.llm.types import LLMResponse, StopReason
    from mloop.messages import TextPart, ToolCallPart
    from mloop.types import TokenUsage

    workspace = Path(tempfile.mkdtemp(prefix="mloop-m3-smoke-")) / "demo-repo"
    shutil.copytree(DEMO_REPO, workspace, ignore=shutil.ignore_patterns("snapshot", "__pycache__"))
    os.chdir(workspace)
    good = (DEMO_REPO / "eval-source" / "reference" / "calculator.py").read_text(encoding="utf-8")

    def run(argv, expect=0):
        code = cli.main(argv)
        assert code == expect, f"exit {code} != {expect} for {argv}"

    def as_json(argv):
        import io
        from contextlib import redirect_stdout
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = cli.main(argv)
        assert code == 0
        return json.loads(buffer.getvalue())

    run(["init", "--yes"])
    run(["eval", "new", "demo-fix", "--tasks-dir", str(workspace / "eval-source")])
    run(["eval", "check", "demo-fix"])
    run(["eval", "freeze", "demo-fix", "--yes"])
    goal_id = as_json(["--json", "goal", "new", "--title", "m3 smoke", "--eval", "demo-fix",
                       "--budget-rounds", "4"])["goal_id"]

    def tool_call() -> LLMResponse:
        return LLMResponse(
            parts=(ToolCallPart(id="c1", name="write_file", arguments={"path": "calculator.py", "content": good}),),
            stop_reason=StopReason.TOOL_USE,
            usage=TokenUsage(input_tokens=10, output_tokens=5),
        )

    def text(t: str) -> LLMResponse:
        return LLMResponse(parts=(TextPart(t),), stop_reason=StopReason.END_TURN,
                           usage=TokenUsage(input_tokens=3, output_tokens=2))

    # baseline: 1 keep + 3 reverts -> template patience (3) stops it cleanly,
    # so the goal stays `running` for the candidate run
    cli._build_model_client = lambda: FakeModelClient(responses=[text("baseline noop")] * 6)
    run(["run", "--goal", goal_id, "--variant", "baseline"])
    # candidate: 2 work iterations + 2 no-change reverts, then budget (4) is
    # exhausted and X3 fires the tool-less wrap-up round -> a 7th response
    cli._build_model_client = lambda: FakeModelClient(responses=[
        tool_call(), text("fix applied"), tool_call(), text("second pass"),
        text("nothing to do"), text("nothing to do"), text("wrap-up summary"),
    ])
    run(["run", "--goal", goal_id, "--variant", "candidate", "--patience", "9"])
    run(["--json", "compare", f"goal:{goal_id}", "baseline", "candidate"])
    probe_goal_id = as_json(["--json", "goal", "new", "--title", "should-run probe",
                             "--eval", "demo-fix"])["goal_id"]
    return workspace, goal_id, probe_goal_id


def smoke_board(workspace: Path, goal_id: str) -> None:
    print(f"\n$ mloop board --port {BOARD_PORT}  (cwd={workspace})")
    proc = subprocess.Popen(
        _child_python([("from mloop.cli import main; "
                        f"raise SystemExit(main(['board', '--port', '{BOARD_PORT}']))"), ""],
                      workspace)[:-1],
        cwd=workspace,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    base = f"http://127.0.0.1:{BOARD_PORT}"
    deadline = time.time() + 30
    health = None
    while time.time() < deadline:
        try:
            status, body = _get(base + "/healthz", timeout=3)
            if status == 200:
                health = json.loads(body)
                break
        except (TimeoutError, urllib.error.URLError, ConnectionError, OSError):
            pass
        if proc.poll() is not None:
            break
        time.sleep(0.5)
    check("board healthz to 200", health is not None and health.get("ok") is True)
    if health is None:
        proc.kill()
        return

    endpoints = [
        ("/", "html"),
        ("/api/goals", "goals"),
        (f"/api/goals/{goal_id}", "goal detail"),
        (f"/api/goals/{goal_id}/ledger", "ledger"),
        (f"/api/goals/{goal_id}/calibration", "calibration"),
        ("/api/approvals", "approvals"),
        (f"/api/reports/{goal_id}", "reports"),
        (f"/api/reports/{goal_id}/candidate", "report by variant"),
    ]
    for path, label in endpoints:
        status, body = _get(base + path)
        ok = status == 200 and len(body) > 2
        check(f"GET {label} ({path})", ok, f"status={status} bytes={len(body)}")

    proc.terminate()
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait(timeout=10)
    time.sleep(1.0)
    with socket.socket() as probe:
        probe.settimeout(2)
        refused = probe.connect_ex(("127.0.0.1", BOARD_PORT)) != 0
    check("port 7737 released after kill", refused)


def smoke_mcp(workspace: Path, goal_id: str, probe_goal_id: str) -> None:
    print("\n$ python -m mloop.mcp  (stdio JSON-RPC)")
    tail = (
        "import json,sys;"
        "from mloop.mcp import serve; serve()"
    )
    requests = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize",
         "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "m3-smoke"}}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        {"jsonrpc": "2.0", "id": 3, "method": "tools/call",
         "params": {"name": "should_run", "arguments": {"goal_id": probe_goal_id}}},
        {"jsonrpc": "2.0", "id": 4, "method": "tools/call",
         "params": {"name": "goal_status", "arguments": {"goal_id": goal_id}}},
        {"jsonrpc": "2.0", "id": 5, "method": "tools/call",
         "params": {"name": "ledger_tail", "arguments": {"goal_id": goal_id, "n": 2}}},
        {"jsonrpc": "2.0", "id": 6, "method": "tools/call",
         "params": {"name": "should_run", "arguments": {"goal_id": goal_id}}},
    ]
    env = dict(os.environ)
    env["PYTHONPATH"] = str(SRC)
    proc = subprocess.run(
        [sys.executable, "-c", tail],
        input=("\n".join(json.dumps(m) for m in requests) + "\n").encode("utf-8"),
        capture_output=True,
        cwd=workspace,
        env=env,
        timeout=120,
        check=False,
    )
    lines = [line for line in proc.stdout.decode("utf-8").splitlines() if line.strip()]
    check("mcp: 6 responses for 6 id-bearing requests", len(lines) == 6, f"got {len(lines)}")
    if len(lines) != 6:
        print(proc.stderr.decode("utf-8", "replace")[:800])
        return
    responses = {json.loads(line)["id"]: json.loads(line) for line in lines}
    check("mcp: initialize echoes protocol version",
          responses[1]["result"]["protocolVersion"] == "2025-06-18")
    tools = responses[2]["result"]["tools"]
    check("mcp: tools/list is exactly 3 read-only tools (AC-M3-3)",
          len(tools) == 3 and {t["name"] for t in tools} == {"should_run", "goal_status", "ledger_tail"},
          ",".join(sorted(t["name"] for t in tools)))
    gate = json.loads(responses[3]["result"]["content"][0]["text"])
    check("mcp: should_run allows a draft goal with eval bound (deterministic gate)",
          gate["should_run"] is True and gate["reason"] == "ok")
    status = json.loads(responses[4]["result"]["content"][0]["text"])
    check("mcp: goal_status returns iterations + calibration",
          status["iterations"] >= 2 and "calibration" in status)
    ledger = json.loads(responses[5]["result"]["content"][0]["text"])
    check("mcp: ledger_tail returns last 2 rows", ledger["n"] == 2 and len(ledger["rows"]) == 2)
    done_gate = json.loads(responses[6]["result"]["content"][0]["text"])
    check("mcp: should_run refuses a done goal (budget-exhausted run closed it)",
          done_gate["should_run"] is False and "status" in done_gate["reason"])


def main() -> int:
    print("=== M3 smoke: board + MCP real-run ===")
    workspace, goal_id, probe_goal_id = _build_workspace()
    print(f"workspace: {workspace}\ngoal: {goal_id}\nprobe goal: {probe_goal_id}")
    smoke_board(workspace, goal_id)
    smoke_mcp(workspace, goal_id, probe_goal_id)
    print("\n=== summary ===")
    for label, ok in results:
        print(f"  {'OK ' if ok else 'BAD'} {label}")
    passed = sum(1 for _, ok in results if ok)
    print(f"\n{passed}/{len(results)} checks matched expected outcomes")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
