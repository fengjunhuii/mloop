"""Black-box AC probes for M3 close (r4): spec ACs only, no implementation reading.

AC-M3-1 runtime leg: live board on 7737, all GET endpoint families, mloop.db
mtime byte-identical before/after.
AC-M3-3: tools/list over real stdio is exactly the 3 read-only tools.
AC-M3-5: hit-rate recomputed from calibration.jsonl alone (file oracle, hand
math in this script) matches what goal_status reports.
Uses the smoke fixture workspace from the r3 smoke run (has goals + ledger +
calibration + reports). Read-only wrt the fixture except the db mtime compare.
"""

import json
import os
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

WS = Path(r"C:\Users\27833\AppData\Local\Temp\mloop-m3-smoke-o18vo828\demo-repo")
SRC = r"C:\fengjunhuii\mloop\mloop\src"
PORT = 7737
failures = []


def check(label, ok, detail=""):
    print(f"  {'OK ' if ok else 'BAD'} {label}{' :: ' + detail if detail else ''}")
    if not ok:
        failures.append(label)


def get(url, timeout=8):
    try:
        with urllib.request.urlopen(url, timeout=timeout) as response:
            return response.status, response.read()
    except urllib.error.HTTPError as error:
        return error.code, error.read()


db = WS / ".mloop" / "mloop.db"
mtime_before = db.stat().st_mtime_ns
size_before = db.stat().st_size

env = dict(os.environ)
env["PYTHONPATH"] = SRC
board = subprocess.Popen(
    [sys.executable, "-c",
     f"import sys; sys.path.insert(0, r'{SRC}'); "
     f"from mloop.cli import main; raise SystemExit(main(['board', '--port', '{PORT}']))"],
    cwd=WS, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env,
)
goal_id = None
deadline = time.time() + 20
up = False
while time.time() < deadline:
    try:
        status, _ = get(f"http://127.0.0.1:{PORT}/healthz", timeout=2)
        if status == 200:
            up = True
            break
    except (urllib.error.URLError, ConnectionError, OSError):
        pass
    if board.poll() is not None:
        break
    time.sleep(0.4)
check("board up on 7737", up)
if up:
    goal_rows = json.loads(get(f"http://127.0.0.1:{PORT}/api/goals")[1])["goals"]
    goal_id = goal_rows[0]["goal_id"]
    paths = ["/", "/healthz", "/api/goals", f"/api/goals/{goal_id}",
             f"/api/goals/{goal_id}/ledger", f"/api/goals/{goal_id}/calibration",
             "/api/approvals", f"/api/reports/{goal_id}"]
    for path in paths:
        status, body = get(f"http://127.0.0.1:{PORT}{path}")
        check(f"GET {path}", status == 200 and len(body) > 2, f"status={status}")
    time.sleep(0.5)
board.terminate()
try:
    board.wait(timeout=10)
except subprocess.TimeoutExpired:
    board.kill(); board.wait(timeout=10)
with socket.socket() as probe:
    probe.settimeout(2)
    check("port released", probe.connect_ex(("127.0.0.1", PORT)) != 0)

mtime_after = db.stat().st_mtime_ns
size_after = db.stat().st_size
check("AC-M3-1: mloop.db mtime+size unchanged across all GETs",
      mtime_before == mtime_after and size_before == size_after,
      f"before={mtime_before} after={mtime_after}")

# AC-M3-3: stdio tools/list is exactly 3 read-only tools
reqs = [
    {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}},
    {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
]
proc = subprocess.run(
    [sys.executable, "-c", "import sys; sys.path.insert(0, r'%s'); from mloop.mcp import serve; serve()" % SRC],
    input=("\n".join(json.dumps(m) for m in reqs) + "\n").encode(),
    capture_output=True, cwd=WS, env=env, timeout=60, check=False,
)
lines = [json.loads(line) for line in proc.stdout.decode().splitlines() if line.strip()]
tools = {r["id"]: r for r in lines}[2]["result"]["tools"]
check("AC-M3-3: tools/list exactly 3 read-only",
      len(tools) == 3 and {t["name"] for t in tools} == {"should_run", "goal_status", "ledger_tail"},
      ",".join(sorted(t["name"] for t in tools)))

# AC-M3-5: recompute hit-rate from calibration.jsonl alone (file oracle)
cal_path = WS / ".mloop" / "ledgers" / goal_id / "calibration.jsonl"
rows = [json.loads(line) for line in cal_path.read_text(encoding="utf-8").splitlines() if line.strip()]
scoreable = [r for r in rows if r["realized"] in ("keep", "revert")]
hits = sum(1 for r in scoreable if r["hit"] == 1)
my_rate = round(hits / len(scoreable), 4) if scoreable else None
print(f"  file oracle: {len(rows)} rows, scoreable={len(scoreable)}, hits={hits}, rate={my_rate}")
reqs5 = [{"jsonrpc": "2.0", "id": 7, "method": "tools/call",
          "params": {"name": "goal_status", "arguments": {"goal_id": goal_id}}}]
proc5 = subprocess.run(
    [sys.executable, "-c", "import sys; sys.path.insert(0, r'%s'); from mloop.mcp import serve; serve()" % SRC],
    input=("\n".join(json.dumps(m) for m in reqs5) + "\n").encode(),
    capture_output=True, cwd=WS, env=env, timeout=60, check=False,
)
line5 = [json.loads(line) for line in proc5.stdout.decode().splitlines() if line.strip()][0]
reported = json.loads(line5["result"]["content"][0]["text"])["calibration"]
check("AC-M3-5: >=5 scoreable iterations and file-recomputed rate == reported",
      len(scoreable) >= 5 and reported["rate"] == my_rate and reported["scoreable"] == len(scoreable),
      f"reported={reported}")

print(f"\nblack-box probes: {len(failures)} failed")
sys.exit(1 if failures else 0)
