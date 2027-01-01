"""Prepare a workspace with one pending approval for the AC-M2-7 TTY human leg.

Same public-API pattern as the executor black-box fixture (tmp/bb-verify-r1/tty/).
"""
import io
import json
import os
import sys
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "src"))

from helpers_evals import make_eval_dir

from mloop import cli
from mloop.approvals import request_approval
from mloop.storage import Store

WS = Path(__file__).resolve().parent / "ws"


def run(argv, expect=None):
    prev = os.getcwd()
    os.chdir(WS)
    buf = io.StringIO()
    try:
        with redirect_stdout(buf):
            code = cli.main(argv)
    finally:
        os.chdir(prev)
    if expect is not None and code != expect:
        raise SystemExit(f"{argv} exited {code}, expected {expect}")
    return code, buf.getvalue()


def main() -> int:
    WS.mkdir(parents=True, exist_ok=True)
    (WS / "calculator.py").write_text(
        "def add(a, b):\n    raise NotImplementedError\n", encoding="utf-8")
    source = make_eval_dir(WS.parent / "evalsrc")
    run(["init"], 0)
    run(["eval", "new", "demo-fix", "--tasks-dir", str(source)], 0)
    run(["eval", "check", "demo-fix"], 0)
    run(["eval", "freeze", "demo-fix", "--yes"], 0)
    run(["goal", "new", "--title", "tty-gate", "--eval", "demo-fix"], 0)
    _, out = run(["--json", "goal", "list"], 0)
    goal_id = json.loads(out)["goals"][-1]["goal_id"]
    store = Store(WS / ".mloop" / "mloop.db")
    try:
        row = request_approval(store, WS / ".mloop", goal_id, "write_file",
                               {"path": "a.txt", "content": "hello"})
    finally:
        store.close()
    result = {"goal_id": goal_id, "approval_id": row["approval_id"], "decision": row["decision"]}
    (WS.parent / "setup-result.json").write_text(
        json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
