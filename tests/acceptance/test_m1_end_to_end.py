"""TASK-14 / AC-M1-6: demo-repo end-to-end over the six M1 commands.

init -> eval new -> eval check -> eval freeze -> goal new -> run (baseline,
candidate) -> compare -> status, all against a copy of tests/fixtures/demo-repo
with a scripted FakeModelClient (zero network). The comparison report's stable
subset must equal the committed snapshot in fixtures/demo-repo/snapshot/ -
goal ids and report file paths are dynamic and excluded from the snapshot.
"""

import io
import json
import shutil
import sys
from contextlib import redirect_stdout
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
DEMO_REPO = REPO_ROOT / "tests" / "fixtures" / "demo-repo"

sys.path.insert(0, str(REPO_ROOT / "tests" / "fixtures"))

from fake_provider import FakeModelClient

from mloop import cli
from mloop.llm.types import LLMResponse, StopReason
from mloop.messages import TextPart, ToolCallPart
from mloop.types import TokenUsage

GOOD_SOLUTION = (DEMO_REPO / "eval-source" / "reference" / "calculator.py").read_text(encoding="utf-8")


def _run(argv: list[str], expect: int) -> int:
    code = cli.main(argv)
    assert code == expect, f"exit {code} != {expect} for {argv}"
    return code


def _tool_call() -> LLMResponse:
    return LLMResponse(
        parts=(ToolCallPart(id="c1", name="write_file", arguments={
            "path": "calculator.py",
            "content": GOOD_SOLUTION,
        }),),
        stop_reason=StopReason.TOOL_USE,
        usage=TokenUsage(input_tokens=10, output_tokens=5),
    )


def _text(text: str) -> LLMResponse:
    return LLMResponse(
        parts=(TextPart(text),),
        stop_reason=StopReason.END_TURN,
        usage=TokenUsage(input_tokens=3, output_tokens=2),
    )


def test_ac_m1_6_demo_repo_end_to_end(tmp_path, monkeypatch) -> None:
    workspace = tmp_path / "demo-repo"
    shutil.copytree(DEMO_REPO, workspace, ignore=shutil.ignore_patterns("snapshot", "__pycache__"))
    monkeypatch.chdir(workspace)

    _run(["init"], 0)
    _run(["eval", "new", "demo-fix", "--tasks-dir", str(workspace / "eval-source")], 0)
    _run(["eval", "check", "demo-fix"], 0)
    _run(["eval", "freeze", "demo-fix", "--yes"], 0)

    buffer = io.StringIO()
    with redirect_stdout(buffer):
        cli.main(["--json", "goal", "new", "--title", "demo end-to-end", "--eval", "demo-fix", "--budget-rounds", "3"])
    goal_id = json.loads(buffer.getvalue())["goal_id"]

    monkeypatch.setattr(cli, "_build_model_client", lambda: FakeModelClient(responses=[_text("nothing to do")] * 6))
    _run(["run", "--goal", goal_id, "--variant", "baseline", "--patience", "2"], 0)

    monkeypatch.setattr(
        cli,
        "_build_model_client",
        lambda: FakeModelClient(responses=[_tool_call(), _text("fix applied"), _text("hold"), _text("hold"), _text("hold")]),
    )
    _run(["run", "--goal", goal_id, "--variant", "candidate", "--patience", "2"], 0)

    buffer = io.StringIO()
    with redirect_stdout(buffer):
        code = cli.main(["--json", "compare", f"goal:{goal_id}", "baseline", "candidate"])
    assert code == 0
    payload = json.loads(buffer.getvalue())

    snapshot = json.loads((DEMO_REPO / "snapshot" / "compare-snapshot.json").read_text(encoding="utf-8"))
    stable = {key: payload[key] for key in snapshot}
    assert stable == snapshot

    _run(["status"], 0)
