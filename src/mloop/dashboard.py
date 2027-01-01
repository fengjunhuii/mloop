"""Local board: loopback-only read-only HTTP projection (F6.2, M3; AC-M3-1).

Zero write paths by construction: this module never opens a database itself
and never touches a ``Store`` - every payload comes from mloop.projection's
mode=ro connection and read-only file reads. The AST scan in
tests/test_dashboard.py enforces the same discipline statically, and the
runtime mtime assertion proves GET endpoints leave mloop.db untouched. Known
and disclosed: a read-only open may create the SQLite *wal-index sidecars*
(-wal/-shm cache files); the db file itself is never written.

Bind contract (D-4): 127.0.0.1 only, default port 7737, no token.
"""

from __future__ import annotations

import json
import re
import sqlite3
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from mloop import projection

DEFAULT_PORT = 7737
_ID_RE = re.compile(r"^[A-Za-z0-9._-]{1,120}$")


class BoardHandler(BaseHTTPRequestHandler):
    """GET-only projection handler; the board dir rides on the server object."""

    server: BoardServer

    # AC-M4-1: a stalled client must not pin a handler thread forever - this
    # is the socket-level timeout (seconds) StreamRequestHandler applies to
    # the connection. Thread model: each connection runs on a daemon worker
    # thread (BoardServer.daemon_threads), so shutdown never joins a stuck
    # handler and any single hung request is bounded by this timeout instead.
    timeout = 30

    def log_message(self, format: str, *args: object) -> None:
        pass  # silent: the board is a local projection, not an audit surface

    def _send_json(self, status: int, payload: dict, *, close: bool = False) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        if close:
            # send_header("Connection", "close") also flips close_connection,
            # so keep-alive clients learn both ways that the socket ends here
            self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(body)

    def _send_html(self, html: str) -> None:
        body = html.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        if path == "/":
            self._send_html(PAGE_HTML)
            return
        if path == "/healthz":
            self._send_json(200, projection.health_payload(self.server.mloop_dir))
            return
        if not path.startswith("/api/"):
            self._send_json(404, {"error": "not found"})
            return
        try:
            self._route_api(path, parse_qs(parsed.query))
        except projection.ProjectionError as error:
            self._send_json(400, {"error": str(error)})
        except (FileNotFoundError, json.JSONDecodeError) as error:
            self._send_json(404, {"error": f"not readable: {error}"})
        except sqlite3.OperationalError as error:
            self._send_json(503, {"error": f"read-only store unavailable: {error}"})
        except Exception as error:  # noqa: BLE001 - deliberately the last-resort net, same contract as mcp.py:194
            # AC-M4-1 last-resort net: an unclassified failure (e.g. a corrupt
            # read-only file raising UnicodeDecodeError, which none of the
            # arms above cover) must still come back as a JSON response -
            # symmetric with mcp's -32603 internal error - never a bare
            # connection reset.
            self._send_json(500, {"error": f"internal error: {type(error).__name__}: {error}"})

    def _route_api(self, path: str, query: dict[str, list[str]]) -> None:
        mloop_dir = self.server.mloop_dir
        parts = [part for part in path[len("/api/") :].split("/") if part]
        if parts == ["goals"]:
            self._send_json(200, projection.goals_payload(mloop_dir))
            return
        if parts == ["approvals"]:
            include_decided = query.get("all", ["0"])[0] in ("1", "true")
            self._send_json(200, projection.approvals_payload(mloop_dir, include_decided))
            return
        if len(parts) >= 2 and parts[0] == "goals":
            goal_id = parts[1]
            _require_id(goal_id)
            if len(parts) == 2:
                payload = projection.goal_detail_payload(mloop_dir, goal_id)
                if payload is None:
                    self._send_json(404, {"error": f"unknown goal: {goal_id}"})
                else:
                    self._send_json(200, payload)
                return
            if len(parts) == 3 and parts[2] == "ledger":
                payload = projection.ledger_payload(mloop_dir, goal_id)
                if projection.get_goal(mloop_dir, goal_id) is None:
                    self._send_json(404, {"error": f"unknown goal: {goal_id}"})
                else:
                    self._send_json(200, payload)
                return
            if len(parts) == 3 and parts[2] == "calibration":
                if projection.get_goal(mloop_dir, goal_id) is None:
                    self._send_json(404, {"error": f"unknown goal: {goal_id}"})
                else:
                    self._send_json(200, projection.calibration_payload(mloop_dir, goal_id))
                return
        if len(parts) == 3 and parts[0] == "reports":
            goal_id, variant = parts[1], parts[2]
            _require_id(goal_id)
            _require_id(variant)
            found = projection.report_for_variant(mloop_dir, goal_id, variant)
            if found is None:
                self._send_json(404, {"error": f"no report for variant {variant}"})
            else:
                self._send_json(200, found)
            return
        if len(parts) == 2 and parts[0] == "reports":
            goal_id = parts[1]
            _require_id(goal_id)
            self._send_json(200, projection.reports_payload(mloop_dir, goal_id))
            return
        self._send_json(404, {"error": "not found"})

    _DRAIN_CAP = 1 << 20  # 1 MiB: the most body bytes any single request may make us read

    def do_POST(self) -> None:
        # Read the declared body before replying: closing the socket with
        # unread inbound bytes makes Windows send RST, which can discard the
        # 405 response before the client reads it (r2 smoke: WinError 10053).
        # Bodies beyond the cap (or chunked) are drained up to the cap and
        # answered with Connection: close - the unread remainder would
        # otherwise be misparsed as the next request on a kept-alive socket
        # (AC-M4-1).
        must_close = self._drain_request_body()
        self._send_json(405, {"error": "board is read-only (F6.2): writes go through the CLI"},
                        close=must_close)

    def _drain_request_body(self) -> bool:
        """Drain the request body; return True when the socket must close.

        Fully draining is only safe for a declared, cap-sized body; chunked
        or oversized bodies are read up to the cap, then abandoned with
        Connection: close. A drain error (client hung up, socket timeout)
        still lets the 405 go out - over a closing connection.
        """
        transfer = (self.headers.get("Transfer-Encoding") or "").lower()
        if "chunked" in transfer:
            return self._drain_capped()
        declared = self.headers.get("Content-Length")
        if not declared:
            return False  # not chunked and no declared length: no body (RFC 9112 6.3)
        try:
            length = int(declared)
        except ValueError:
            return True  # bogus framing: the stream content is untrustworthy
        if length == 0:
            return False
        if length < 0:
            return True
        if length <= self._DRAIN_CAP:
            return self._drain_exact(length)
        return self._drain_capped()

    def _drain_exact(self, length: int) -> bool:
        try:
            self.rfile.read(length)
        except (TimeoutError, OSError):
            return True  # partial read: stream state unknown, do not reuse
        return False

    def _drain_capped(self) -> bool:
        try:
            self.rfile.read(self._DRAIN_CAP)
        except (TimeoutError, OSError):
            pass  # keep whatever reply path is still possible
        return True

    do_PUT = do_POST
    do_DELETE = do_POST
    do_PATCH = do_POST


class BoardServer(ThreadingHTTPServer):
    # Thread model (AC-M4-1): one daemon worker per connection - the process
    # can exit without joining a stuck handler, and per-request hangs are
    # bounded by BoardHandler.timeout (30s socket timeout).
    daemon_threads = True
    # review F2: HTTPServer's default allow_reuse_address=1 means SO_REUSEADDR
    # on Windows, which lets a second board silently double-bind the same port
    # (requests keep going to the first instance). Binding must fail loudly.
    allow_reuse_address = False

    def __init__(self, mloop_dir: Path, port: int) -> None:
        self.mloop_dir = mloop_dir
        super().__init__(("127.0.0.1", port), BoardHandler)


def _require_id(value: str) -> None:
    if value in {".", ".."} or not _ID_RE.match(value):
        raise projection.ProjectionError(f"invalid id segment: {value!r}")


def serve(mloop_dir: Path, port: int = DEFAULT_PORT, *, announce: bool = True) -> None:
    """Run the board in the foreground until Ctrl+C (no reload, loopback only)."""
    serve_server(BoardServer(mloop_dir, port), announce=announce)


def serve_server(server: BoardServer, *, announce: bool = True) -> None:
    """Serve on an already-bound server (bind errors surface to the caller)."""
    if announce:
        # bind host is the literal 127.0.0.1 we passed BoardServer (D-4 loopback)
        bound_port = server.server_address[1]
        print(f"mloop board: http://127.0.0.1:{bound_port}/ (read-only, loopback)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


PAGE_HTML = """<!doctype html>
<html lang="zh">
<head>
<meta charset="utf-8">
<title>MLoop Board</title>
<style>
  body { font-family: system-ui, sans-serif; margin: 16px; background: #fafafa; color: #1a1a1a; }
  h1 { font-size: 18px; } h2 { font-size: 15px; margin-top: 20px; }
  table { border-collapse: collapse; margin: 8px 0; width: 100%; background: #fff; }
  th, td { border: 1px solid #ddd; padding: 4px 8px; font-size: 13px; text-align: left; }
  th { background: #f0f0f0; }
  tr[data-id] { cursor: pointer; } tr.sel { background: #eef; }
  .mono { font-family: ui-monospace, monospace; font-size: 12px; }
  .badge { display: inline-block; padding: 1px 6px; border-radius: 8px; background: #eee; font-size: 12px; }
  #ledger-view { background: #fff; border: 1px solid #ddd; padding: 8px; }
  .empty { color: #888; font-size: 13px; }
</style>
</head>
<body>
<h1>MLoop Board <span class="badge">read-only · loopback</span></h1>
<h2>Goals</h2>
<table id="goals"><thead><tr>
  <th>title</th><th>status</th><th>budget</th><th>eval</th><th>ledger</th>
  <th>best</th><th>hit-rate</th><th>pause_reason</th>
</tr></thead><tbody></tbody></table>
<h2>Ledger</h2>
<div id="ledger-view"><span class="empty">select a goal row above</span></div>
<h2>Approval queue (pending)</h2>
<table id="approvals"><thead><tr>
  <th>goal</th><th>action</th><th>preview</th><th>approval_id</th>
</tr></thead><tbody></tbody></table>
<script>
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
async function jget(url) { const r = await fetch(url); if (!r.ok) throw new Error(url + " -> " + r.status); return r.json(); }
function rateCell(summary) {
  if (!summary || summary.rate === null || summary.rate === undefined)
    return `<span class="empty">n/a (${summary ? summary.scoreable : 0} scoreable)</span>`;
  return `${summary.rate} (${summary.hits}/${summary.scoreable}${summary.computable ? ", computable" : ", <5"})`;
}
async function loadGoals() {
  const data = await jget("/api/goals");
  const tb = document.querySelector("#goals tbody");
  tb.innerHTML = "";
  for (const g of data.goals) {
    const tr = document.createElement("tr");
    tr.dataset.id = g.goal_id;
    tr.innerHTML = `<td>${esc(g.title)}</td><td><span class="badge">${esc(g.status)}</span></td>`
      + `<td>${esc(g.budget_state)}</td><td class="mono">${esc(g.eval_id ?? "-")}</td>`
      + `<td>${esc(g.ledger_rows)}</td><td class="mono">${esc(g.best ? g.best.signal_value : "-")}</td>`
      + `<td>${esc(g.calibration ? (g.calibration.rate ?? "n/a") : "n/a")}</td>`
      + `<td>${esc(g.pause_reason ?? "-")}</td>`;
    tr.onclick = () => { document.querySelectorAll("#goals tr.sel").forEach(x => x.classList.remove("sel"));
      tr.classList.add("sel"); loadLedger(g.goal_id); };
    tb.appendChild(tr);
  }
  if (!data.goals.length) tb.innerHTML = `<tr><td colspan="8"><span class="empty">no goals yet</span></td></tr>`;
}
async function loadLedger(goalId) {
  const data = await jget(`/api/goals/${encodeURIComponent(goalId)}/ledger`);
  const view = document.getElementById("ledger-view");
  const rows = data.rows || [];
  const keep = rows.filter(r => r.decision === "keep" && isFinite(parseFloat(r.signal_value)))
    .map(r => ({ iter: r.iter, v: parseFloat(r.signal_value) }));
  let curve = "";
  if (keep.length > 1) {
    const vs = keep.map(p => p.v), lo = Math.min(...vs), hi = Math.max(...vs);
    const span = (hi - lo) || 1;
    const pts = keep.map((p, i) => `${10 + i * (280 / Math.max(keep.length - 1, 1))},${50 - ((p.v - lo) / span) * 40}`).join(" ");
    curve = `<svg width="300" height="60"><polyline points="${pts}" fill="none" stroke="#36c" stroke-width="2"/></svg>`;
  }
  const body = rows.slice(-10).reverse().map(r =>
    `<tr><td>${esc(r.iter)}</td><td class="mono">${esc(r.signal_value)}</td>`
    + `<td><span class="badge">${esc(r.decision)}</span></td><td class="mono">${esc(r.best_pointer ?? "-")}</td></tr>`).join("");
  view.innerHTML = `<div>${curve || '<span class="empty">no curve (need >=2 keep scores)</span>'}</div>`
    + `<table><thead><tr><th>iter</th><th>signal</th><th>decision</th><th>best_ptr</th></tr></thead><tbody>${body}</tbody></table>`;
}
async function loadApprovals() {
  const data = await jget("/api/approvals");
  const tb = document.querySelector("#approvals tbody");
  tb.innerHTML = (data.approvals || []).map(a =>
    `<tr><td class="mono">${esc(a.goal_id)}</td><td>${esc(a.action)}</td>`
    + `<td class="mono">${esc((a.preview_payload || "").slice(0, 80))}</td>`
    + `<td class="mono">${esc(a.approval_id)}</td></tr>`).join("");
  if (!(data.approvals || []).length) tb.innerHTML = `<tr><td colspan="4"><span class="empty">queue empty</span></td></tr>`;
}
loadGoals().then(loadApprovals).catch(e => { document.body.prepend("board error: " + e); });
</script>
</body>
</html>
"""

__all__ = ["DEFAULT_PORT", "PAGE_HTML", "BoardHandler", "BoardServer", "serve", "serve_server"]
