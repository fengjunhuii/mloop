"""M3 shared scaffolding: a workspace with frozen eval, run goals, compare
report, calibration rows, and a pending approval - the read-only projection
surface (board + MCP) is verified against this shape.
"""

from __future__ import annotations

import io
import json
import shutil
import sys
from contextlib import redirect_stdout
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
DEMO_REPO = REPO_ROOT / "tests" / "fixtures" / "demo-repo"

sys.path.insert(0, str(REPO_ROOT / "tests" / "fixtures"))

from fake_provider import FakeModelClient

from mloop import cli
from mloop.llm.types import LLMResponse, StopReason
from mloop.messages import TextPart, ToolCallPart
from mloop.types import TokenUsage

GOOD_SOLUTION = (DEMO_REPO / "eval-source" / "reference" / "calculator.py").read_text(encoding="utf-8")
START_SOLUTION = (DEMO_REPO / "eval-source" / "start" / "calculator.py").read_text(encoding="utf-8")
PARTIAL_SOLUTION = "def add(a, b):\n    return a + b\n\n\ndef sub(a, b):\n    return a - b\n"


def _write(path: str, content: str) -> LLMResponse:
    return LLMResponse(
        parts=(ToolCallPart(id="c1", name="write_file", arguments={"path": path, "content": content}),),
        stop_reason=StopReason.TOOL_USE,
        usage=TokenUsage(input_tokens=10, output_tokens=5),
    )


def _text(text: str) -> LLMResponse:
    return LLMResponse(
        parts=(TextPart(text),),
        stop_reason=StopReason.END_TURN,
        usage=TokenUsage(input_tokens=3, output_tokens=2),
    )


def run_cli(argv: list[str], expect: int = 0) -> int:
    code = cli.main(argv)
    assert code == expect, f"exit {code} != {expect} for {argv}"
    return code


def cli_json(argv: list[str]) -> dict:
    buffer = io.StringIO()
    with redirect_stdout(buffer):
        code = cli.main(argv)
    assert code == 0, f"exit {code} != 0 for {argv}"
    return json.loads(buffer.getvalue())


def build_workspace(tmp_path: Path, monkeypatch, with_pending_approval: bool = True) -> tuple[Path, str]:
    """Frozen eval + baseline run + 5-iteration candidate run + compare
    report + optional pending approval. Calibration across both legs:
    9 scoreable rows / 6 hits (candidate leg alone 3/5). Returns (workspace, goal_id)."""
    workspace = tmp_path / "ws"
    shutil.copytree(DEMO_REPO, workspace, ignore=shutil.ignore_patterns("snapshot", "__pycache__"))
    monkeypatch.chdir(workspace)
    run_cli(["init"])
    run_cli(["eval", "new", "demo-fix", "--tasks-dir", str(workspace / "eval-source")])
    run_cli(["eval", "check", "demo-fix"])
    run_cli(["eval", "freeze", "demo-fix", "--yes"])
    goal_id = cli_json(["--json", "goal", "new", "--title", "m3 board fixture", "--eval", "demo-fix"])["goal_id"]

    # baseline: 1 keep at the 0.0 start score + 3 patience reverts (4 calibration
    # rows, 3 hits) - the template-seeded patience (3, D-15) is what stops it
    monkeypatch.setattr(cli, "_build_model_client", lambda: FakeModelClient(responses=[_text("nothing to do")] * 10))
    run_cli(["run", "--goal", goal_id, "--variant", "baseline"])

    # candidate: 5 iterations, 3 hits of 5 scoreable (improve/keep, improve/keep,
    # not_improve/revert, improve/revert, improve/revert) - optimize-loop template
    # patience (3) is what stops the run, exercising the D-15 template seed
    monkeypatch.setattr(cli, "_build_model_client", lambda: FakeModelClient(responses=[
        _write("calculator.py", PARTIAL_SOLUTION), _text("partial fix"),
        _write("calculator.py", GOOD_SOLUTION), _text("full fix"),
        _text("nothing to do"),
        _write("calculator.py", START_SOLUTION), _text("worse idea"),
        _write("calculator.py", GOOD_SOLUTION), _text("re-apply best"),
    ]))
    run_cli(["run", "--goal", goal_id, "--variant", "candidate"])

    run_cli(["--json", "compare", f"goal:{goal_id}", "baseline", "candidate"])

    if with_pending_approval:
        from mloop.approvals import request_approval
        from mloop.storage import Store
        store = Store(workspace / ".mloop" / "mloop.db")
        try:
            request_approval(store, workspace / ".mloop", goal_id, "write_file",
                             {"path": "notes.md", "content": "queued for human"})
        finally:
            store.close()
    return workspace, goal_id
