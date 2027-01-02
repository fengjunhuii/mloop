"""AC-M3-1 (F6.2): the board is a read-only projection.

Static leg: an AST scan over dashboard.py + projection.py must find no write
calls (no Store, no execute/commit, no file-write calls, no write SQL
literals); the only sqlite3.connect in the tree sits in open_ro with mode=ro.
Runtime leg: a live board on an ephemeral port serves every GET endpoint from
fixture data, unknown resources 404, mutations 405 - and mloop.db's mtime is
bit-identical before/after (plus goals payload == `mloop status --json`).
"""

import ast
import json
import re
import socket
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import pytest

from helpers_m3 import build_workspace, cli_json
from mloop import cli
from mloop.dashboard import DEFAULT_PORT, PAGE_HTML, BoardServer

REPO_ROOT = Path(__file__).resolve().parents[1]
SCAN_TARGETS = [
    REPO_ROOT / "src" / "mloop" / "dashboard.py",
    REPO_ROOT / "src" / "mloop" / "projection.py",
]

WRITE_CALL_NAMES = {
    # Store write API + sqlite write methods
    "execute", "executemany", "executescript", "commit", "rollback",
    "insert_goal", "update_goal", "acquire_lease", "release_lease", "renew_lease",
    "takeover_lease", "force_lease", "set_kill_flag", "update_goal_flags_all",
    "set_global_flag", "insert_todo", "claim_todo", "settle_todo",
    "update_todo_status", "insert_approval", "decide_approval", "upsert_eval",
    "insert_trial", "record_trial_settlement", "supersede_trials",
    "append_ledger", "append_calibration",
    # filesystem writes
    "write_text", "write_bytes", "mkdir", "unlink", "rmdir", "rmtree",
    "rename", "replace", "touch",
}

WRITE_SQL_RE = re.compile(
    r"^\s*(INSERT|UPDATE|DELETE|CREATE|DROP|ALTER|REPLACE|VACUUM|PRAGMA)\b", re.IGNORECASE
)


def _calls_and_strings(tree: ast.AST) -> tuple[set[str], set[str], list[ast.Call]]:
    call_names: set[str] = set()
    strings: set[str] = set()
    calls: list[ast.Call] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            calls.append(node)
            func = node.func
            if isinstance(func, ast.Attribute):
                call_names.add(func.attr)
            elif isinstance(func, ast.Name):
                call_names.add(func.id)
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            strings.add(node.value)
    return call_names, strings, calls


def _open_call_mode(call: ast.Call) -> str:
    """Mode of an open() call, covering both positions and the keyword form.

    builtins.open(path, mode) puts the mode second; Path.open(mode) puts it
    first - the attribute form is scanned too (review F-3: write opens used
    to escape the gate through ``path.open("w")``).
    """
    mode_index = 1 if isinstance(call.func, ast.Name) and call.func.id == "open" else 0
    mode: object = None
    if len(call.args) > mode_index and isinstance(call.args[mode_index], ast.Constant):
        mode = call.args[mode_index].value
    for keyword in call.keywords:
        if keyword.arg == "mode" and isinstance(keyword.value, ast.Constant):
            mode = keyword.value.value
    return mode if isinstance(mode, str) else "r"


def _write_open_hits(tree: ast.AST) -> list[str]:
    """open() calls (bare or attribute form) whose mode is not the read default."""
    _, _, calls = _calls_and_strings(tree)
    return [
        ast.dump(call.func)
        for call in calls
        if (
            (isinstance(call.func, ast.Name) and call.func.id == "open")
            or (isinstance(call.func, ast.Attribute) and call.func.attr == "open")
        )
        and _open_call_mode(call) != "r"
    ]


def test_ast_scan_finds_no_write_calls() -> None:
    for target in SCAN_TARGETS:
        tree = ast.parse(target.read_text(encoding="utf-8"))
        call_names, strings, calls = _calls_and_strings(tree)
        write_hits = call_names & (WRITE_CALL_NAMES - {"execute"})
        assert not write_hits, f"{target.name} contains write calls: {sorted(write_hits)}"
        sql_hits = {s for s in strings if WRITE_SQL_RE.search(s)}
        assert not sql_hits, f"{target.name} contains write SQL literals: {sorted(sql_hits)}"
        store_calls = [c for c in calls if isinstance(c.func, ast.Name) and c.func.id == "Store"]
        assert not store_calls, f"{target.name} instantiates Store"
        write_opens = _write_open_hits(tree)
        assert not write_opens, f"{target.name} opens files for writing (any call form): {write_opens}"
        connects = [
            c for c in calls
            if isinstance(c.func, ast.Attribute) and c.func.attr == "connect"
        ]
        executes = [c for c in calls if isinstance(c.func, ast.Attribute) and c.func.attr == "execute"]
        if target.name == "projection.py":
            assert len(connects) == 1, "sqlite3.connect must appear exactly once (open_ro)"
            source = target.read_text(encoding="utf-8")
            assert "mode=ro" in source, "the single connect must be the read-only URI"
            for call in executes:
                sql = call.args[0].value if call.args and isinstance(call.args[0], ast.Constant) else ""
                assert isinstance(sql, str) and sql.lstrip().upper().startswith("SELECT"), \
                    f"projection.execute must be a SELECT literal, got: {sql[:60]!r}"
        else:
            assert not connects, f"{target.name} must not call connect directly"
            assert not executes, f"{target.name} must not touch sqlite cursors at all"


@pytest.mark.parametrize("snippet", [
    "open('x', 'w')",
    "open('x', mode='w')",
    "Path('x').open('w')",
    "Path('x').open(mode='a')",
])
def test_write_open_scan_catches_every_call_form(snippet) -> None:
    # review F-3 (r5): attribute-form write opens used to escape the scan
    assert _write_open_hits(ast.parse(snippet)), f"gate must catch: {snippet}"


@pytest.mark.parametrize("snippet", [
    "open('x')",
    "open('x', 'r')",
    "Path('x').open('r', encoding='utf-8')",
    "path.read_text()",
])
def test_write_open_scan_passes_read_forms(snippet) -> None:
    assert _write_open_hits(ast.parse(snippet)) == []


def test_board_bind_contract_is_loopback_default_7737(tmp_path, monkeypatch) -> None:
    assert DEFAULT_PORT == 7737  # D-4
    # review-discipline r5: the bind host is asserted by behavior (what the
    # server actually binds), not by grepping dashboard.py source text
    workspace, _goal_id = build_workspace(tmp_path, monkeypatch)
    server = BoardServer(workspace / ".mloop", 0)
    try:
        host, _port = server.server_address
    finally:
        server.server_close()
    assert host == "127.0.0.1", "bind must be loopback-only"


@pytest.fixture()
def board(tmp_path, monkeypatch):
    workspace, goal_id = build_workspace(tmp_path, monkeypatch)
    server = BoardServer(workspace / ".mloop", 0)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{port}"
    yield workspace, goal_id, base
    server.shutdown()
    server.server_close()
    monkeypatch.chdir(REPO_ROOT)


def _get(base: str, path: str) -> tuple[int, dict | str]:
    try:
        with urllib.request.urlopen(base + path, timeout=10) as response:
            body = response.read().decode("utf-8")
            status = response.status
    except urllib.error.HTTPError as error:
        body = error.read().decode("utf-8")
        status = error.code
    try:
        return status, json.loads(body)
    except json.JSONDecodeError:
        return status, body


def _snapshot_mtime(db: Path) -> dict[str, int]:
    snap = {db.name: db.stat().st_mtime_ns}
    for suffix in ("-wal", "-shm"):
        sidecar = db.with_name(db.name + suffix)
        if sidecar.exists():
            snap[sidecar.name] = sidecar.stat().st_mtime_ns
    return snap


def test_all_get_endpoints_serve_and_leave_db_mtime_unchanged(board) -> None:
    workspace, goal_id, base = board
    db = workspace / ".mloop" / "mloop.db"
    before = _snapshot_mtime(db)

    endpoints = [
        "/",
        "/healthz",
        "/api/goals",
        f"/api/goals/{goal_id}",
        f"/api/goals/{goal_id}/ledger",
        f"/api/goals/{goal_id}/calibration",
        "/api/approvals",
        "/api/approvals?all=1",
        f"/api/reports/{goal_id}",
        f"/api/reports/{goal_id}/candidate",
    ]
    for path in endpoints:
        status, body = _get(base, path)
        assert status == 200, f"{path} -> {status}: {body}"

    with urllib.request.urlopen(base + "/", timeout=10) as response:
        assert response.headers.get_content_type() == "text/html"
    status, health = _get(base, "/healthz")
    assert health["ok"] is True
    status, goals = _get(base, "/api/goals")
    assert len(goals["goals"]) == 1 and goals["goals"][0]["ledger_rows"] > 0
    # review F3: the Goals table renders best + hit-rate columns, so the
    # payload must produce them (dead-column regression guard)
    row = goals["goals"][0]
    assert row["best"] is not None and row["best"]["signal_value"] == "1.0000"
    assert row["calibration"]["rate"] is not None and row["calibration"]["scoreable"] >= 5
    status, detail = _get(base, f"/api/goals/{goal_id}")
    assert detail["calibration"]["computable"] is True
    assert detail["best"]["signal_value"] == "1.0000"
    status, rows = _get(base, f"/api/goals/{goal_id}/ledger")
    assert rows["rows"] and rows["rows"][0]["decision"] in ("keep", "revert")
    status, calib = _get(base, f"/api/goals/{goal_id}/calibration")
    assert calib["summary"]["rate"] is not None
    status, approvals = _get(base, "/api/approvals")
    assert len(approvals["approvals"]) == 1  # pending only
    status, all_approvals = _get(base, "/api/approvals?all=1")
    assert len(all_approvals["approvals"]) == 1
    status, reports = _get(base, f"/api/reports/{goal_id}")
    assert len(reports["reports"]) == 1
    status, report = _get(base, f"/api/reports/{goal_id}/candidate")
    assert report["payload"]["eval_id"] == "demo-fix"
    status, _body = _get(base, f"/api/reports/{goal_id}/ghost-variant")
    assert status == 404

    after = _snapshot_mtime(db)
    # AC-M3-1, literal: mloop.db's mtime is untouched by every GET. Note: the
    # read-only opens may create/touch the -wal/-shm *wal-index sidecars*
    # (SQLite read-only WAL semantics) - those are cache files, never the db.
    assert after["mloop.db"] == before["mloop.db"], "GET endpoints must not touch mloop.db mtime"


def test_error_paths_404_400_405(board) -> None:
    _workspace, goal_id, base = board
    status, _body = _get(base, "/api/goals/00000000-0000-0000-0000-000000000000/ledger")
    assert status == 404
    status, _body = _get(base, "/api/goals/../ledger")
    assert status == 400  # traversal segment refused before any lookup
    status, _body = _get(base, "/api/nope")
    assert status == 404
    status, _body = _get(base, f"/api/goals/{goal_id}/../ledger")
    assert status == 404
    req = urllib.request.Request(base + f"/api/goals/{goal_id}", method="POST", data=b"{}")
    try:
        urllib.request.urlopen(req, timeout=10)
        raise AssertionError("POST must be refused")
    except urllib.error.HTTPError as error:
        assert error.code == 405
        assert b"read-only" in error.read()
    status, _body = _get(base, "/favicon.ico")
    assert status == 404


def test_post_405_survives_late_arriving_body(board) -> None:
    # r2 smoke (logs/s002-smoke.log): do_POST used to reply without draining
    # the request body; when the body segment landed after the server parsed
    # the headers, closing the socket with unread inbound bytes sent RST and
    # the client lost the 405 (WinError 10053). Split-send + delayed read
    # reopens that window deterministically; drain-first closes it.
    _workspace, goal_id, base = board
    port = urllib.parse.urlsplit(base).port
    head = (f"POST /api/goals/{goal_id} HTTP/1.0\r\nHost: {base}\r\n"
            f"Content-Length: 2\r\n\r\n").encode()
    for _ in range(5):
        with socket.create_connection(("127.0.0.1", port), timeout=10) as sock:
            sock.sendall(head)
            time.sleep(0.01)
            sock.sendall(b"{}")
            time.sleep(0.02)
            reply = sock.recv(4096)
        assert b" 405 " in reply, f"405 lost to RST race, got: {reply!r}"


def test_corrupt_ledger_file_still_serves_json(board) -> None:
    # AC-M4-1: a corrupt (non-UTF-8) read-only file must surface as a JSON
    # error response (500, symmetric with mcp's -32603), never a bare RST -
    # the old except chain covered FileNotFoundError/JSONDecodeError/
    # OperationalError only, so UnicodeDecodeError escaped and dropped the
    # connection.
    workspace, goal_id, base = board
    ledger = workspace / ".mloop" / "ledgers" / goal_id / "ledger.jsonl"
    assert ledger.is_file()
    ledger.write_bytes(b"\xff\xfe not utf-8 \x80\x81")
    status, body = _get(base, f"/api/goals/{goal_id}/ledger")
    assert status == 500
    assert isinstance(body, dict) and "internal error" in body["error"]
    status, body = _get(base, f"/api/goals/{goal_id}")  # detail reads the same ledger
    assert status == 500 and isinstance(body, dict)
    status, body = _get(base, "/api/goals")  # listing reads every ledger
    assert status == 500 and isinstance(body, dict)


def test_405_drain_bounds_close_oversized_and_chunked(board) -> None:
    # AC-M4-1: bodies beyond the 1 MiB cap (declared or chunked) are drained
    # up to the cap and answered with Connection: close - a kept-alive socket
    # would misparse the unread remainder as the next request. A small
    # declared body still drains fully without forcing a close (r2 behavior).
    _workspace, goal_id, base = board
    port = urllib.parse.urlsplit(base).port
    host_header = f"127.0.0.1:{port}"

    def exchange(head: bytes, body: bytes, shutdown: bool) -> bytes:
        with socket.create_connection(("127.0.0.1", port), timeout=10) as sock:
            sock.sendall(head)
            if body:
                sock.sendall(body)
            if shutdown:
                sock.shutdown(socket.SHUT_WR)
            chunks = []
            while True:
                part = sock.recv(4096)
                if not part:
                    break
                chunks.append(part)
            return b"".join(chunks)

    oversized_head = (f"POST /api/goals/{goal_id} HTTP/1.1\r\nHost: {host_header}\r\n"
                      "Content-Length: 2097152\r\n\r\n").encode()
    reply = exchange(oversized_head, b"x" * 1024, shutdown=True)
    assert b" 405 " in reply
    assert b"connection: close" in reply.lower()

    chunked_head = (f"POST /api/goals/{goal_id} HTTP/1.1\r\nHost: {host_header}\r\n"
                    "Transfer-Encoding: chunked\r\n\r\n").encode()
    reply = exchange(chunked_head, b"2\r\n{}\r\n0\r\n\r\n", shutdown=True)
    assert b" 405 " in reply
    assert b"connection: close" in reply.lower()

    small_head = (f"POST /api/goals/{goal_id} HTTP/1.1\r\nHost: {host_header}\r\n"
                  "Content-Length: 2\r\n\r\n").encode()
    with socket.create_connection(("127.0.0.1", port), timeout=10) as sock:
        sock.sendall(small_head)
        sock.sendall(b"{}")
        reply = sock.recv(4096)
    assert b" 405 " in reply
    assert b"connection: close" not in reply.lower()


def test_variant_report_discloses_corrupt_latest(board) -> None:
    # review F-6 (r5): a corrupt newest report used to be skipped silently,
    # serving an older report as if it were the latest; the skip is now
    # disclosed, consistent with the list endpoint marking the same file
    workspace, goal_id, base = board
    reports_dir = workspace / ".mloop" / "reports" / goal_id
    readable = sorted(reports_dir.glob("*.json"))
    assert readable, "fixture must archive a compare report"
    corrupt_name = "zz-corrupt-report.json"  # sorts after every real report
    (reports_dir / corrupt_name).write_text("{not json", encoding="utf-8")

    status, listing = _get(base, f"/api/reports/{goal_id}")
    assert status == 200
    corrupt_entries = [entry for entry in listing["reports"] if entry["file"] == corrupt_name]
    assert corrupt_entries and corrupt_entries[0]["payload"] == {"unreadable": True}

    status, found = _get(base, f"/api/reports/{goal_id}/candidate")
    assert status == 200
    assert found["file"] == readable[0].name  # the older readable report...
    assert found["payload"]["eval_id"] == "demo-fix"
    assert found["unreadable_skipped"] == [corrupt_name]  # ...with the skip disclosed


def test_goals_payload_matches_status_json(board, monkeypatch) -> None:
    workspace, _goal_id, base = board

    monkeypatch.chdir(workspace)
    status_payload = cli_json(["--json", "status"])
    _status, board_payload = _get(base, "/api/goals")
    assert board_payload == status_payload


def test_board_cli_port_guard_refuses_before_serving(board, capsys, monkeypatch) -> None:
    workspace, _goal_id, _base = board

    monkeypatch.chdir(workspace)
    code = cli.main(["board", "--port", "99999"])
    assert code == 2  # port guard fires before any bind
    assert "99999" in capsys.readouterr().err


def test_second_board_on_same_port_refuses_loudly(board) -> None:
    # review F2a: SO_REUSEADDR (allow_reuse_address=True) let a second board
    # silently double-bind while requests kept going to the first instance -
    # rebinding the same port must raise instead
    workspace, _goal_id, base = board
    _status, _body = _get(base, "/api/goals")  # first board is live
    bound = urllib.parse.urlparse(base).port
    with pytest.raises(OSError):
        BoardServer(workspace / ".mloop", bound)


def test_occupied_port_is_usage_error_exit_2(tmp_path, monkeypatch, capsys) -> None:
    # review F2b: a port held by a plain socket must exit 2 with a message,
    # never a raw traceback (contract: OSError surfaces as usage error)
    workspace, _goal_id = build_workspace(tmp_path, monkeypatch)
    holder = socket.socket()
    holder.bind(("127.0.0.1", 0))
    holder.listen(1)
    port = holder.getsockname()[1]
    monkeypatch.chdir(workspace)
    try:
        code = cli.main(["board", "--port", str(port)])
    finally:
        holder.close()
    assert code == 2
    assert "bind" in capsys.readouterr().err


def test_page_html_renders_the_four_views() -> None:
    assert "MLoop Board" in PAGE_HTML
    assert "read-only" in PAGE_HTML
    for marker in ("/api/goals", "/api/approvals", "/ledger", "calibration"):
        assert marker in PAGE_HTML, f"page must reference {marker}"
    assert "mloop.db" not in PAGE_HTML  # the page never surfaces storage internals


# ---------------------------------------------------------------- AC-M5-3 (TASK-3)

_PAGE_STRUCTURE_IDS = ("goals", "ledger-view", "approvals")
_API_FETCH_WHITELIST = ("/api/goals", "/api/approvals")


def _assert_page_structure_contract(html: str, source: str) -> None:
    """AC-M5-3 B1: key structure + zero-external-dependency discipline, on
    whatever HTML a given source produced (module constant or served body)."""
    assert '<html lang="zh">' in html, f"{source}: page must declare lang=zh"
    for element_id in _PAGE_STRUCTURE_IDS:
        assert f'id="{element_id}"' in html, f"{source}: missing #{element_id}"
    assert html.count("<script") == 1, f"{source}: exactly one script block"
    assert not re.search(r"<script[^>]*\bsrc=", html), f"{source}: external script src"
    assert not re.search(r"<link[^>]*\bhref=", html), f"{source}: external css href"
    assert html.count("<style") == 1, f"{source}: styles must stay inline"
    # two static data tables; a third <table lives in the ledger JS template
    # literal (rendered client-side), so count <table id= for the static pair
    assert html.count("<table id=") == 2, f"{source}: goals + approvals tables"
    assert '<table id="goals">' in html and '<table id="approvals">' in html
    # B2: the JS data surface is exactly the three whitelisted fetch targets —
    # everything goes through jget(), which only ever hits /api/* GET endpoints
    fetched = re.findall(r'jget\(\s*[`"\']([^`"\']+)[`"\']', html)
    assert len(fetched) == 3, f"{source}: expected 3 jget calls, got {fetched}"
    for target in fetched:
        ok = target in _API_FETCH_WHITELIST or (
            target.startswith("/api/goals/") and target.endswith("/ledger")
        )
        assert ok, f"{source}: fetch target outside whitelist: {target}"
    assert html.count("fetch(") == 1, f"{source}: fetch() must stay inside jget()"


def test_page_html_module_source_meets_structure_contract() -> None:
    _assert_page_structure_contract(PAGE_HTML, "PAGE_HTML")


def test_board_serves_page_meeting_structure_contract(board) -> None:
    _workspace, _goal_id, base = board
    with urllib.request.urlopen(base + "/", timeout=10) as response:
        served = response.read().decode("utf-8")
    assert served == PAGE_HTML, "served page must be the module constant verbatim"
    _assert_page_structure_contract(served, "GET /")
