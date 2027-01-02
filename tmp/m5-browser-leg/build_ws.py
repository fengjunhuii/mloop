import io, json, os, shutil, sys
from contextlib import redirect_stdout
from pathlib import Path
ROOT = Path(r"C:\fengjunhuii\mloop\mloop")
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "tests" / "fixtures"))
from helpers_m3 import DEMO_REPO, PARTIAL_SOLUTION, GOOD_SOLUTION, START_SOLUTION, _text, _write
from mloop import cli
from fake_provider import FakeModelClient
WS = Path(r"C:\fengjunhuii\mloop\mloop\tmp\m5-browser-leg\ws")
def run(argv, expect=0):
    code = cli.main(argv)
    assert code == expect, f"exit {code} for {argv}"
def jrun(argv):
    buf = io.StringIO()
    with redirect_stdout(buf):
        code = cli.main(argv)
    assert code == 0
    return json.loads(buf.getvalue())
if WS.exists():
    shutil.rmtree(WS)
shutil.copytree(DEMO_REPO, WS, ignore=shutil.ignore_patterns("snapshot", "__pycache__"))
os.chdir(WS)
run(["init"])
run(["eval", "new", "demo-fix", "--tasks-dir", str(WS / "eval-source")])
run(["eval", "check", "demo-fix"])
run(["eval", "freeze", "demo-fix", "--yes"])
goal_id = jrun(["--json", "goal", "new", "--title", "m3 board fixture", "--eval", "demo-fix"])["goal_id"]
cli._build_model_client = lambda: FakeModelClient(responses=[_text("nothing to do")] * 10)
run(["run", "--goal", goal_id, "--variant", "baseline"])
cli._build_model_client = lambda: FakeModelClient(responses=[
    _write("calculator.py", PARTIAL_SOLUTION), _text("partial fix"),
    _write("calculator.py", GOOD_SOLUTION), _text("full fix"),
    _text("nothing to do"),
    _write("calculator.py", START_SOLUTION), _text("worse idea"),
    _write("calculator.py", GOOD_SOLUTION), _text("re-apply best"),
])
run(["run", "--goal", goal_id, "--variant", "candidate"])
run(["--json", "compare", f"goal:{goal_id}", "baseline", "candidate"])
(WS.parent / "ws-meta.json").write_text(json.dumps({"goal_id": goal_id}, indent=2), encoding="utf-8")
print(json.dumps({"goal_id": goal_id}))
