"""M2 command-surface real-run smoke (profile.run_smoke; TASK-16): the M2 commands
executed on Windows through cli.main with a scripted fake model client (zero
network), asserting exit codes. Companion to tmp/m1-cli-smoke-r5 (M1 surface):
this one covers halt/unhalt, goal pause/resume, approve list + non-TTY y (X12),
budget show/raise (confirm gate), audit, doctor, run refusal tiers.

Run from anywhere; output is captured next to this script.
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

sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO / "tests" / "fixtures"))

from fake_provider import FakeModelClient

from mloop import cli
from mloop.llm.types import LLMResponse, StopReason
from mloop.messages import TextPart
from mloop.storage import Store
from mloop.types import TokenUsage

EXIT_OK, EXIT_USAGE = 0, 2
results: list[tuple[str, int, bool]] = []
ORIGINAL_STDIN = sys.stdin


def invoke(label: str, argv: list[str], expect: int) -> None:
    print(f"\n$ mloop {' '.join(argv)}")
    code = cli.main(argv)
    ok = code == expect
    results.append((label, code, ok))
    print(f"  exit={code} (expected {expect}) -> {'OK' if ok else 'MISMATCH'}")


def main() -> int:
    workspace = Path(tempfile.mkdtemp(prefix="mloop-m2-smoke-")) / "demo-repo"
    shutil.copytree(DEMO_REPO, workspace, ignore=shutil.ignore_patterns("snapshot", "__pycache__"))
    import os

    os.chdir(workspace)
    print(f"workspace: {workspace}")

    invoke("init (safety.yaml template lands)", ["init", "--yes"], EXIT_OK)
    assert (workspace / ".mloop" / "safety.yaml").is_file(), "init must create safety.yaml"
    invoke("eval new", ["eval", "new", "demo-fix", "--tasks-dir", str(workspace / "eval-source")], EXIT_OK)
    invoke("eval check", ["eval", "check", "demo-fix"], EXIT_OK)
    invoke("eval freeze", ["eval", "freeze", "demo-fix", "--yes"], EXIT_OK)

    buffer = io.StringIO()
    with redirect_stdout(buffer):
        cli.main(["--json", "goal", "new", "--title", "m2 smoke", "--eval", "demo-fix", "--budget-rounds", "4"])
    goal_id = json.loads(buffer.getvalue())["goal_id"]

    cli._build_model_client = lambda: FakeModelClient(responses=[LLMResponse(
        parts=(TextPart("nothing to do"),), stop_reason=StopReason.END_TURN,
        usage=TokenUsage(input_tokens=1, output_tokens=1))] * 8)

    invoke("run baseline", ["run", "--goal", goal_id, "--variant", "baseline", "--patience", "9"], EXIT_OK)

    invoke("halt", ["halt"], EXIT_OK)
    invoke("run refused under kill switch", ["run", "--goal", goal_id, "--variant", "baseline"], EXIT_USAGE)
    invoke("unhalt", ["unhalt"], EXIT_OK)

    # pause/resume need a draft goal: the budget run above closed goal_id out
    # into done, and done->paused is an illegal edge by design (spec 4.2)
    buffer = io.StringIO()
    with redirect_stdout(buffer):
        cli.main(["--json", "goal", "new", "--title", "m2 smoke draft", "--eval", "demo-fix"])
    draft_id = json.loads(buffer.getvalue())["goal_id"]
    invoke("goal pause (draft goal)", ["goal", "pause", draft_id, "--yes"], EXIT_OK)
    invoke("run refused while paused", ["run", "--goal", draft_id, "--variant", "baseline"], EXIT_USAGE)
    invoke("goal resume", ["goal", "resume", draft_id, "--yes"], EXIT_OK)
    invoke("pause done goal refused (no such edge)", ["goal", "pause", goal_id, "--yes"], EXIT_USAGE)

    # F-06: goal lease needs --force (spec 5.3 contract, X10)
    invoke("goal lease without --force refused", ["goal", "lease", draft_id], EXIT_USAGE)
    invoke("goal lease --force (audited takeover)", ["goal", "lease", draft_id, "--force"], EXIT_OK)

    invoke("approve list (empty)", ["approve", "list"], EXIT_OK)

    sys.stdin = io.StringIO("")  # non-TTY stand-in (isatty False)
    try:
        invoke("budget raise without --yes refused", ["budget", "raise", goal_id, "--rounds", "9"], EXIT_USAGE)
        invoke("budget raise --yes", ["budget", "raise", goal_id, "--rounds", "9", "--yes"], EXIT_OK)
        invoke("budget show", ["budget", "show", goal_id], EXIT_OK)
        invoke("audit export", ["audit"], EXIT_OK)
        invoke("doctor", ["doctor"], EXIT_OK)

        store = Store(workspace / ".mloop" / "mloop.db")
        try:
            from mloop.approvals import request_approval
            row = request_approval(store, workspace / ".mloop", goal_id, "write_file",
                                   {"path": "notes.md", "content": "hi"})
            approval_id = row["approval_id"]
        finally:
            store.close()
        invoke("approve show", ["approve", "show", approval_id], EXIT_OK)
        invoke("approve y non-TTY refused (X12)", ["approve", "y", approval_id], EXIT_USAGE)
        # F-12: y + --always is a contradiction -> refused before deciding
        invoke("approve y --always refused (F-12)", ["approve", "y", approval_id, "--always"], EXIT_USAGE)
        store = Store(workspace / ".mloop" / "mloop.db")
        try:
            row = store.get_approval(approval_id)
        finally:
            store.close()
        undecied = row is not None and row["decision"] is None
        print(f"  approval decision still NULL after non-TTY y: {undecied} -> "
              f"{'OK' if undecied else 'MISMATCH'}")
        results.append(("non-TTY y left decision NULL", 0, undecied))
    finally:
        sys.stdin = ORIGINAL_STDIN

    print("\n=== summary ===")
    for label, code, ok in results:
        print(f"  {'OK ' if ok else 'BAD'} exit={code} {label}")
    passed = sum(1 for _, _, ok in results if ok)
    print(f"\n{passed}/{len(results)} invocations matched expected outcomes")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
