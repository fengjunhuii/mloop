import io, json, os, sys
from contextlib import redirect_stdout
from pathlib import Path
ROOT = Path(r"C:\fengjunhuii\mloop\mloop")
sys.path.insert(0, str(ROOT / "tests")); sys.path.insert(0, str(ROOT / "tests" / "fixtures")); sys.path.insert(0, str(ROOT / "src"))
from helpers_evals import make_eval_dir
from mloop import cli
from mloop.approvals import request_approval
from mloop.storage import Store
WS = Path(r"C:\fengjunhuii\mloop\mloop\tmp\tty-n-leg\ws")
def run(argv, expect=None):
    prev = os.getcwd(); os.chdir(WS)
    buf = io.StringIO()
    try:
        with redirect_stdout(buf):
            code = cli.main(argv)
    finally:
        os.chdir(prev)
    assert expect is None or code == expect, f"{argv} exit {code}"
    return code, buf.getvalue()
WS.mkdir(parents=True, exist_ok=True)
(WS / "calculator.py").write_text("def add(a, b):\n    raise NotImplementedError\n", encoding="utf-8")
source = make_eval_dir(WS.parent / "evalsrc")
run(["init"], 0)
run(["eval", "new", "demo-fix", "--tasks-dir", str(source)], 0)
run(["eval", "check", "demo-fix"], 0)
run(["eval", "freeze", "demo-fix", "--yes"], 0)
run(["goal", "new", "--title", "tty-n-gate", "--eval", "demo-fix"], 0)
_, out = run(["--json", "goal", "list"], 0)
goal_id = json.loads(out)["goals"][-1]["goal_id"]
store = Store(WS / ".mloop" / "mloop.db")
row = request_approval(store, WS / ".mloop", goal_id, "write_file", {"path": "n-leg.txt", "content": "deny me"})
store.close()
print(json.dumps({"goal_id": goal_id, "approval_id": row["approval_id"]}))
