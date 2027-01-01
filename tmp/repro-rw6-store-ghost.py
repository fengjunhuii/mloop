"""rw6 rework probe: prove the CANTOPEN mechanism and stress the failing sequence.

Part A (mechanism): a WAL sqlite db whose -wal/-shm sidecar names are held by an
external handle (the AV real-time-scanner analog) must reproduce
`sqlite3.OperationalError: unable to open database file` at PRAGMA
journal_mode=WAL on the NEXT open, and must recover when the handle releases.
Two hold variants:
  A1 hold-without-share-delete  (open() in child: share read/write, no delete)
  A2 delete-pending ghost       (child opens with FILE_SHARE_DELETE, parent
                                 deletes -> name occupied but invisible)

Part B (field sequence): the exact failing sequence from
tests/acceptance/test_m2_drills.py::_prepare and tests/test_doctor.py b4 —
init -> eval new -> eval check -> eval freeze via cli.main in-process — under
concurrent file churn (create/delete small trees in %TEMP%), N iterations,
count Store-open failures and record signatures.

Windows-only probe (msvcrt/ctypes). stdlib only.
"""

from __future__ import annotations

import ctypes
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO / "tests"))

from helpers_evals import make_eval_dir  # noqa: E402
from mloop import cli  # noqa: E402

GENERIC_READ = 0x80000000
OPEN_EXISTING = 3
FILE_SHARE_READ = 1
FILE_SHARE_WRITE = 2
FILE_SHARE_DELETE = 4
INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value


def part_a(tmp_root: Path) -> None:
    print("=== Part A: mechanism proof (v2, path bug fixed) ===", flush=True)

    def fresh_db(tag: str) -> tuple[Path, Path]:
        d = tmp_root / f"a-{tag}"
        d.mkdir()
        db = d / "mloop.db"
        conn = sqlite3.connect(str(db), isolation_level=None)
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("CREATE TABLE t(x INTEGER)")
        conn.execute("INSERT INTO t VALUES (1)")
        return d, conn

    hold_child = (
        "import sys, time\n"
        "mode = sys.argv[1]\n"
        "paths = sys.argv[2:-1]\n"
        "if mode == 'nodelete':\n"
        "    handles = [open(p, 'rb') for p in paths]\n"
        "elif mode == 'exclusive':\n"
        "    import ctypes\n"
        "    GENERIC_READ = 0x80000000\n"
        "    OPEN_EXISTING = 3\n"
        "    INVALID = ctypes.c_void_p(-1).value\n"
        "    handles = []\n"
        "    for p in paths:\n"
        "        h = ctypes.windll.kernel32.CreateFileW(p, GENERIC_READ, 0, None, OPEN_EXISTING, 0, None)\n"
        "        if h == INVALID or h == -1:\n"
        "            print('OPENFAIL', p, ctypes.GetLastError(), flush=True)\n"
        "        else:\n"
        "            handles.append(h)\n"
        "else:\n"
        "    import ctypes\n"
        "    GENERIC_READ = 0x80000000\n"
        "    SHARE_ALL = 7\n"
        "    OPEN_EXISTING = 3\n"
        "    INVALID = ctypes.c_void_p(-1).value\n"
        "    handles = []\n"
        "    for p in paths:\n"
        "        h = ctypes.windll.kernel32.CreateFileW(p, GENERIC_READ, SHARE_ALL, None, OPEN_EXISTING, 0, None)\n"
        "        if h == INVALID or h == -1:\n"
        "            print('OPENFAIL', p, ctypes.GetLastError(), flush=True)\n"
        "        else:\n"
        "            handles.append(h)\n"
        "print('HELD', len(handles), flush=True)\n"
        "time.sleep(float(sys.argv[-1]))\n"
    )
    child_path = tmp_root / "hold_child.py"
    child_path.write_text(hold_child, encoding="utf-8")

    # a1/a2: sidecars exist while conn1 is open; a child process holds them;
    # conn1 closes (delete may fail under hold); conn2 must ride it out or fail.
    # a3-exclusive: dwShareMode=0 - the real-time AV scan pattern; sqlite must
    # then fail CANTOPEN at PRAGMA time (the exact field signature).
    variants = (
        ("a1-nodelete", "nodelete"),
        ("a2-ghost", "sharedelete"),
        ("a3-exclusive", "exclusive"),
    )
    for tag, mode in variants:
        d, conn1 = fresh_db(tag)
        db = d / "mloop.db"
        targets = [str(db.with_suffix(".db-wal")), str(db.with_suffix(".db-shm"))]
        present = [p for p in targets if Path(p).exists()]
        print(f"[{tag}] sidecars while conn1 open: {[Path(p).name for p in present]}", flush=True)
        if mode == "sharedelete":
            child = subprocess.Popen(
                [sys.executable, str(child_path), mode, *targets, "15"],
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
            )
            print(f"[{tag}] child: {child.stdout.readline().strip()}", flush=True)
            # ghost them: mark for deletion while the child holds the handle
            for p in present:
                try:
                    os.remove(p)
                    print(f"[{tag}] ghosted: {Path(p).name}", flush=True)
                except OSError as error:
                    print(f"[{tag}] ghost failed {Path(p).name}: {error}", flush=True)
        else:
            child = subprocess.Popen(
                [sys.executable, str(child_path), mode, *present, "15"],
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
            )
            print(f"[{tag}] child: {child.stdout.readline().strip()}", flush=True)
        time.sleep(0.3)
        conn1.close()
        time.sleep(0.3)
        try:
            conn2 = sqlite3.connect(str(db), isolation_level=None)
            conn2.execute("PRAGMA journal_mode=WAL").fetchone()
            conn2.execute("SELECT 1").fetchone()
            print(f"[{tag}] reopen under hold: OK", flush=True)
            conn2.close()
            result = "REOPEN-OK"
        except sqlite3.OperationalError as error:
            result = f"REOPEN-FAIL: {error}"
            print(f"[{tag}] {result}", flush=True)
        child.terminate()
        child.wait(timeout=30)
        time.sleep(0.5)
        try:
            conn3 = sqlite3.connect(str(db), isolation_level=None)
            conn3.execute("PRAGMA journal_mode=WAL").fetchone()
            print(f"[{tag}] reopen after release: OK", flush=True)
            conn3.close()
        except sqlite3.OperationalError as error:
            print(f"[{tag}] STILL FAILING after release: {error}", flush=True)
        print(f"[{tag}] verdict: {result}", flush=True)


def churn_worker(stop: threading.Event, idx: int) -> None:
    """Create/delete small file trees in %TEMP% - the pytest tmp-cleanup + pyc churn analog."""
    base = Path(tempfile.gettempdir()) / f"rw6-churn-{idx}"
    base.mkdir(exist_ok=True)
    n = 0
    try:
        while not stop.is_set():
            d = base / f"tree-{n % 4}"
            if d.exists():
                shutil.rmtree(d, ignore_errors=True)
            d.mkdir(parents=True)
            sub = d / "__pycache__"
            sub.mkdir()
            for i in range(120):
                (d / f"f{i:03d}.py").write_text("x = 1\n", encoding="utf-8")
                (sub / f"f{i:03d}.cpython-312.pyc").write_bytes(b"\x00" * 512)
            n += 1
            time.sleep(0.05)
    finally:
        shutil.rmtree(base, ignore_errors=True)


def run_seq(workspace: Path, argv: list[str]) -> tuple[int, str]:
    prev = os.getcwd()
    os.chdir(workspace)
    try:
        code = cli.main(argv)
    except Exception as error:  # probe records, never masks
        return -1, f"{type(error).__name__}: {error}"
    finally:
        os.chdir(prev)
    return code, ""


def part_b(tmp_root: Path, iterations: int) -> None:
    print(f"=== Part B: field-sequence stress x{iterations} under churn ===", flush=True)
    stop = threading.Event()
    workers = [threading.Thread(target=churn_worker, args=(stop, i), daemon=True) for i in range(3)]
    for w in workers:
        w.start()
    fails = []
    try:
        for i in range(iterations):
            ws_root = tmp_root / f"b-iter-{i}"
            ws_root.mkdir()
            workspace = ws_root / "repo"
            workspace.mkdir()
            (workspace / "calculator.py").write_text(
                "def add(a, b):\n    raise NotImplementedError\n", encoding="utf-8"
            )
            source = make_eval_dir(ws_root / "evalsrc")
            steps = [
                (["init"], 0),
                (["eval", "new", "demo-fix", "--tasks-dir", str(source)], 0),
                (["eval", "check", "demo-fix"], 0),
                (["eval", "freeze", "demo-fix", "--yes"], 0),
            ]
            outcome = "ok"
            for argv, expect in steps:
                code, err = run_seq(workspace, argv)
                if code != expect:
                    outcome = f"FAIL {argv[0]}: exit {code} (want {expect}) {err}"
                    if "OperationalError" in err or "unable to open" in err:
                        outcome += " <CANTOPEN-FAMILY>"
                    break
            print(f"[iter {i}] {outcome}", flush=True)
            if outcome != "ok":
                fails.append((i, outcome))
    finally:
        stop.set()
        for w in workers:
            w.join(timeout=10)
    print(f"=== Part B summary: {len(fails)}/{iterations} failed ===", flush=True)
    for i, outcome in fails:
        print(f"  iter {i}: {outcome}", flush=True)


def main() -> int:
    tmp_root = Path(tempfile.mkdtemp(prefix="rw6-probe-"))
    print(f"probe root: {tmp_root}", flush=True)
    part_a(tmp_root)
    if "--a-only" in sys.argv:
        shutil.rmtree(tmp_root, ignore_errors=True)
        return 0
    iterations = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else 12
    part_b(tmp_root, iterations)
    shutil.rmtree(tmp_root, ignore_errors=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
