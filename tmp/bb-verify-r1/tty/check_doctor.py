"""AC-M2-9 manual leg: doctor exit tiers 0/1/2 on injected fixtures, via CLI only.

tier 2: bare directory (no .mloop)         -> expect exit 2
tier 0: healthy workspace (frozen eval+goal) -> expect exit 0, score 100
tier 1: healthy workspace + pending approval -> expect exit 1, score<100, approve action
"""
import io
import json
import os
import sys
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "tests" / "fixtures"))
sys.path.insert(0, str(ROOT / "src"))

from helpers_evals import make_eval_dir  # noqa: E402

from mloop import cli  # noqa: E402
from mloop.approvals import request_approval  # noqa: E402
from mloop.storage import Store  # noqa: E402

BASE = Path(__file__).resolve().parent


def cli_run(cwd: Path, argv) -> tuple[int, str]:
    prev = os.getcwd()
    os.chdir(cwd)
    buf = io.StringIO()
    try:
        with redirect_stdout(buf):
            code = cli.main(argv)
    finally:
        os.chdir(prev)
    return code, buf.getvalue()


def build_workspace(ws: Path) -> None:
    ws.mkdir(parents=True, exist_ok=True)
    (ws / "calculator.py").write_text(
        "def add(a, b):\n    raise NotImplementedError\n", encoding="utf-8")
    source = make_eval_dir(ws.parent / f"evalsrc-{ws.name}")
    for argv in (["init"],
                 ["eval", "new", "demo-fix", "--tasks-dir", str(source)],
                 ["eval", "check", "demo-fix"],
                 ["eval", "freeze", "demo-fix", "--yes"],
                 ["goal", "new", "--title", "doctor", "--eval", "demo-fix"]):
        code, _ = cli_run(ws, argv)
        assert code == 0, (ws, argv, code)


def main() -> int:
    # tier 2: bare directory
    bare = BASE / "doctor-bare"
    bare.mkdir(exist_ok=True)
    code2, out2 = cli_run(bare, ["doctor"])
    print(f"tier2 bare: exit={code2} out={out2.strip()[:120]!r}")

    # tier 0: healthy workspace
    healthy = BASE / "doctor-healthy"
    build_workspace(healthy)
    code0, out0 = cli_run(healthy, ["doctor"])
    print(f"tier0 healthy: exit={code0} out={out0.strip()[:200]!r}")

    # tier 1: inject a pending approval
    store = Store(healthy / ".mloop" / "mloop.db")
    try:
        goal_id = store.list_goals()[0]["goal_id"]
        row = request_approval(store, healthy / ".mloop", goal_id, "write_file",
                               {"path": "x.txt"})
    finally:
        store.close()
    code1, out1 = cli_run(healthy, ["doctor"])
    print(f"tier1 pending-approval: exit={code1} out={out1.strip()[:300]!r}")

    ok = (code2 == 2 and code0 == 0 and code1 == 1
          and "100" in out0 and "approve" in out1)
    print("DOCTOR-TIERS:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
