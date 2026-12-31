"""AC-M1-7 real-run evidence (TASK-12): the six M1 commands actually executed
on Windows through cli.main with a scripted fake model client (zero network),
asserting exit codes. Output is captured to six-commands-r3.log next to this
script; run from anywhere, it locates the repo and the demo fixture itself.
"""

import io
import json
import shutil
import sys
import tempfile
from contextlib import redirect_stdout
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
DEMO_REPO = REPO / "tests" / "fixtures" / "demo-repo"

sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO / "tests" / "fixtures"))

from fake_provider import FakeModelClient  # noqa: E402

from mloop import cli  # noqa: E402
from mloop.llm.types import LLMResponse, StopReason  # noqa: E402
from mloop.messages import TextPart, ToolCallPart  # noqa: E402
from mloop.types import TokenUsage  # noqa: E402

GOOD_SOLUTION = (DEMO_REPO / "eval-source" / "reference" / "calculator.py").read_text(encoding="utf-8")

EXIT_OK, EXIT_FINDINGS, EXIT_USAGE = 0, 1, 2
results: list[tuple[str, int, bool]] = []


def invoke(label: str, argv: list[str], expect: int) -> None:
    print(f"\n$ mloop {' '.join(argv)}")
    code = cli.main(argv)
    ok = code == expect
    results.append((label, code, ok))
    print(f"  exit={code} (expected {expect}) -> {'OK' if ok else 'MISMATCH'}")


def main() -> int:
    workspace = Path(tempfile.mkdtemp(prefix="mloop-cli-smoke-")) / "demo-repo"
    shutil.copytree(DEMO_REPO, workspace, ignore=shutil.ignore_patterns("snapshot", "__pycache__"))
    import os

    os.chdir(workspace)
    print(f"workspace: {workspace}")

    invoke("init", ["init"], EXIT_OK)
    invoke("init duplicate refused", ["init"], EXIT_USAGE)
    invoke("eval new", ["eval", "new", "demo-fix", "--tasks-dir", str(workspace / "eval-source")], EXIT_OK)
    invoke("eval check", ["eval", "check", "demo-fix"], EXIT_OK)
    invoke("eval freeze", ["eval", "freeze", "demo-fix", "--yes"], EXIT_OK)
    invoke("eval freeze refrozen refused", ["eval", "freeze", "demo-fix", "--yes"], EXIT_USAGE)
    invoke("eval repair on frozen refused", ["eval", "repair", "demo-fix", "--reason", "not needed"], EXIT_USAGE)

    buffer = io.StringIO()
    with redirect_stdout(buffer):
        cli.main(["--json", "goal", "new", "--title", "cli smoke", "--eval", "demo-fix", "--budget-rounds", "3"])
    goal_id = json.loads(buffer.getvalue())["goal_id"]

    cli._build_model_client = lambda: FakeModelClient(responses=[LLMResponse(
        parts=(TextPart("nothing to do"),), stop_reason=StopReason.END_TURN,
        usage=TokenUsage(input_tokens=1, output_tokens=1))] * 6)
    invoke("goal list", ["goal", "list"], EXIT_OK)
    invoke("goal show", ["goal", "show", goal_id], EXIT_OK)
    invoke("run baseline", ["run", "--goal", goal_id, "--variant", "baseline", "--patience", "2"], EXIT_OK)

    cli._build_model_client = lambda: FakeModelClient(responses=[
        LLMResponse(parts=(ToolCallPart(id="c1", name="write_file", arguments={
            "path": "calculator.py", "content": GOOD_SOLUTION}),),
        stop_reason=StopReason.TOOL_USE, usage=TokenUsage(input_tokens=10, output_tokens=5)),
        LLMResponse(parts=(TextPart("fix applied"),), stop_reason=StopReason.END_TURN,
                    usage=TokenUsage(input_tokens=3, output_tokens=2)),
    ] + [LLMResponse(parts=(TextPart("hold"),), stop_reason=StopReason.END_TURN,
                     usage=TokenUsage(input_tokens=3, output_tokens=2))] * 3)
    invoke("run candidate", ["run", "--goal", goal_id, "--variant", "candidate", "--patience", "2"], EXIT_OK)
    invoke("compare", ["--json", "compare", f"goal:{goal_id}", "baseline", "candidate"], EXIT_OK)
    invoke("status", ["status"], EXIT_OK)
    invoke("compare unknown goal refused", ["compare", "no-such-goal", "a", "b"], EXIT_USAGE)

    print("\n=== summary ===")
    for label, code, ok in results:
        print(f"  {'OK ' if ok else 'BAD'} exit={code} {label}")
    passed = sum(1 for _, _, ok in results if ok)
    print(f"\n{passed}/{len(results)} invocations matched expected exit codes")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
