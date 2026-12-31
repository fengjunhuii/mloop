"""r8 probe: reproduce lease race and dump both children's exit codes + stderr."""
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests" / "fixtures"))
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "src"))

from helpers_evals import make_eval_dir  # noqa: E402
from mloop import cli  # noqa: E402

SRC = ROOT / "src"


def run_in(cwd, argv):
    prev = os.getcwd()
    os.chdir(cwd)
    try:
        return cli.main(argv)
    finally:
        os.chdir(prev)


def capture_goal(workspace):
    import contextlib, io, json
    prev = os.getcwd()
    os.chdir(workspace)
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf):
            cli.main(["--json", "goal", "list"])
    finally:
        os.chdir(prev)
    return json.loads(buf.getvalue())["goals"][0]["goal_id"]


LAUNCHER = """
import sys, time
from pathlib import Path

tag = sys.argv[1]
barrier_dir = Path(sys.argv[2])

from mloop import cli

(barrier_dir / f"ready-{tag}").touch()
deadline = time.time() + 60
while len(list(barrier_dir.glob("ready-*"))) < 2 and time.time() < deadline:
    time.sleep(0.005)

sys.exit(cli.main(sys.argv[3:]))
"""


def main():
    import tempfile
    tmp = Path(tempfile.mkdtemp(prefix="lease-probe-r8-"))
    workspace = tmp / "repo"
    workspace.mkdir()
    (workspace / "calculator.py").write_text("def add(a, b):\n    raise NotImplementedError\n", encoding="utf-8")
    source = make_eval_dir(tmp / "evalsrc")
    run_in(workspace, ["init"])
    run_in(workspace, ["eval", "new", "demo-fix", "--tasks-dir", str(source)])
    run_in(workspace, ["eval", "check", "demo-fix"])
    run_in(workspace, ["eval", "freeze", "demo-fix", "--yes"])
    run_in(workspace, ["goal", "new", "--title", "probe", "--eval", "demo-fix"])
    goal_id = capture_goal(workspace)

    for attempt in range(5):
        barrier = tmp / f"barrier-{attempt}"
        barrier.mkdir()
        env = dict(os.environ)
        env["PYTHONPATH"] = str(SRC)
        kids = []
        for tag in ("0", "1"):
            kids.append(subprocess.Popen(
                [sys.executable, "-c", LAUNCHER, tag, str(barrier),
                 "run", "--goal", goal_id, "--termination", "dry"],
                cwd=workspace, env=env,
                stdout=subprocess.PIPE, stderr=subprocess.PIPE))
        deadline = time.time() + 90
        while any(k.poll() is None for k in kids) and time.time() < deadline:
            time.sleep(0.2)
        print(f"--- attempt {attempt}: codes {[k.returncode for k in kids]}")
        for i, k in enumerate(kids):
            err = (k.stderr.read() or b"").decode("utf-8", "replace")
            out = (k.stdout.read() or b"").decode("utf-8", "replace")
            if k.returncode != 0 or attempt == 0:
                print(f"  child {i} rc={k.returncode}")
                if err.strip():
                    print(f"  stderr: {err.strip()[:500]}")
                if out.strip():
                    print(f"  stdout: {out.strip()[:300]}")


if __name__ == "__main__":
    main()
