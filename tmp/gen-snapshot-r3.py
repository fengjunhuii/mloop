"""One-off snapshot builder (TASK-14): run the demo-repo end-to-end flow once
and write the stable subset of the compare report to
tests/fixtures/demo-repo/snapshot/compare-snapshot.json. The E2E test asserts
against this committed baseline; rerun pytest twice afterwards to confirm
the report is deterministic across runs.
"""

import io
import json
import shutil
import sys
import tempfile
from contextlib import redirect_stdout
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
DEMO_REPO = REPO / "tests" / "fixtures" / "demo-repo"

sys.path.insert(0, str(REPO / "tests" / "fixtures"))
sys.path.insert(0, str(REPO / "src"))

from fake_provider import FakeModelClient  # noqa: E402

from mloop import cli  # noqa: E402
from mloop.llm.types import LLMResponse, StopReason  # noqa: E402
from mloop.messages import TextPart, ToolCallPart  # noqa: E402
from mloop.types import TokenUsage  # noqa: E402

GOOD_SOLUTION = (DEMO_REPO / "eval-source" / "reference" / "calculator.py").read_text(encoding="utf-8")


def tool_call() -> LLMResponse:
    return LLMResponse(
        parts=(ToolCallPart(id="c1", name="write_file", arguments={
            "path": "calculator.py",
            "content": GOOD_SOLUTION,
        }),),
        stop_reason=StopReason.TOOL_USE,
        usage=TokenUsage(input_tokens=10, output_tokens=5),
    )


def text(text: str) -> LLMResponse:
    return LLMResponse(
        parts=(TextPart(text),),
        stop_reason=StopReason.END_TURN,
        usage=TokenUsage(input_tokens=3, output_tokens=2),
    )


def main() -> None:
    workspace = Path(tempfile.mkdtemp(prefix="mloop-snapshot-")) / "demo-repo"
    shutil.copytree(DEMO_REPO, workspace, ignore=shutil.ignore_patterns("snapshot", "__pycache__"))
    import os

    os.chdir(workspace)
    assert cli.main(["init"]) == 0
    assert cli.main(["eval", "new", "demo-fix", "--tasks-dir", str(workspace / "eval-source")]) == 0
    assert cli.main(["eval", "check", "demo-fix"]) == 0
    assert cli.main(["eval", "freeze", "demo-fix", "--yes"]) == 0

    buffer = io.StringIO()
    with redirect_stdout(buffer):
        cli.main(["--json", "goal", "new", "--title", "demo end-to-end", "--eval", "demo-fix", "--budget-rounds", "3"])
    goal_id = json.loads(buffer.getvalue())["goal_id"]

    cli._build_model_client = lambda: FakeModelClient(responses=[text("nothing to do")] * 6)
    assert cli.main(["run", "--goal", goal_id, "--variant", "baseline", "--patience", "2"]) == 0

    cli._build_model_client = lambda: FakeModelClient(
        responses=[tool_call(), text("fix applied"), text("hold"), text("hold"), text("hold")]
    )
    assert cli.main(["run", "--goal", goal_id, "--variant", "candidate", "--patience", "2"]) == 0

    buffer = io.StringIO()
    with redirect_stdout(buffer):
        code = cli.main(["--json", "compare", f"goal:{goal_id}", "baseline", "candidate"])
    assert code == 0
    payload = json.loads(buffer.getvalue())

    dynamic = {"goal_id", "ledger_ref", "report_file"}
    stable = {key: value for key, value in payload.items() if key not in dynamic}
    snapshot_path = DEMO_REPO / "snapshot" / "compare-snapshot.json"
    snapshot_path.parent.mkdir(parents=True, exist_ok=True)
    snapshot_path.write_text(json.dumps(stable, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"snapshot written to {snapshot_path}")
    print(json.dumps(stable, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
