"""MCP stdio server (F6.3, M3; AC-M3-3): exactly three read-only tools.

Transport: newline-delimited UTF-8 JSON-RPC 2.0 per the MCP stdio convention
(one message per line, no embedded newlines). serve() forces both pipe ends to
UTF-8: the piped default on zh-CN Windows is the locale codec (gbk), which
crashed the server on any non-GBK character and emitted non-UTF-8 bytes for
Chinese text (review F-1). The tool list is a closed set - should_run /
goal_status / ledger_tail - and every payload comes from mloop.projection's
mode=ro connection, so hosts can never write through this server. Launch:
``python -I -m mloop.mcp`` from a workspace with ``.mloop/``.
"""

from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

import mloop
from mloop import projection
from mloop.cli import UsageError, find_mloop_dir

SUPPORTED_TOOLS: list[dict] = [
    {
        "name": "should_run",
        "description": "Deterministic pre-flight gate decision for a goal (F2.3, zero LLM): "
        "kill switch / status / eval binding / pending approvals. Read-only.",
        "inputSchema": {
            "type": "object",
            "properties": {"goal_id": {"type": "string", "description": "goal_id (UUIDv7)"}},
            "required": ["goal_id"],
        },
    },
    {
        "name": "goal_status",
        "description": "Goal row plus iteration count, best keep snapshot, and calibration "
        "hit-rate summary. Read-only.",
        "inputSchema": {
            "type": "object",
            "properties": {"goal_id": {"type": "string", "description": "goal_id (UUIDv7)"}},
            "required": ["goal_id"],
        },
    },
    {
        "name": "ledger_tail",
        "description": "Last n rows of the goal's append-only run ledger (default 10, cap 100). "
        "Read-only.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "goal_id": {"type": "string", "description": "goal_id (UUIDv7)"},
                "n": {"type": "integer", "description": "tail length, clamped to 0-100 (default 10; n<=0 yields an empty tail)"},
            },
            "required": ["goal_id"],
        },
    },
]

# MCP protocol revisions this server speaks (AC-M4-14; AC-M5-4 adds 2025-03-26):
# a client asking for a version outside the set gets the server's latest,
# never an echo of garbage. New-version admission bar (AC-M5-4演进判据): a
# revision joins this set only when host ecosystems have adopted it AND its
# behavior deltas are non-breaking for our three read-only tools (no new
# required handshake semantics) — otherwise it stays out and negotiates to latest.
_SUPPORTED_PROTOCOL_VERSIONS = ("2024-11-05", "2025-03-26", "2025-06-18")
_PROTOCOL_VERSION_LATEST = "2025-06-18"


class ProjectionToolError(Exception):
    """A tool call with bad arguments or an unservable target (tool-level error)."""


def _mloop_dir() -> Path:
    return find_mloop_dir()


def _tool_result(payload: dict) -> dict:
    text = json.dumps(payload, ensure_ascii=False)
    return {"content": [{"type": "text", "text": text}], "isError": False}


def _tool_error(message: str) -> dict:
    return {"content": [{"type": "text", "text": message}], "isError": True}


def _need_id(arguments: dict) -> str:
    goal_id = arguments.get("goal_id")
    if not isinstance(goal_id, str) or not goal_id:
        raise ProjectionToolError("goal_id must be a non-empty string")
    return goal_id


def call_tool(name: str, arguments: dict, mloop_dir: Path) -> dict:
    """Dispatch one tools/call; tool-level failures become isError results."""
    if name == "should_run":
        goal_id = _need_id(arguments)
        payload = projection.should_run_payload(mloop_dir, goal_id)
        if payload is None:
            return _tool_error(f"unknown goal: {goal_id}")
        return _tool_result(payload)
    if name == "goal_status":
        goal_id = _need_id(arguments)
        payload = projection.goal_status_payload(mloop_dir, goal_id)
        if payload is None:
            return _tool_error(f"unknown goal: {goal_id}")
        return _tool_result(payload)
    if name == "ledger_tail":
        goal_id = _need_id(arguments)
        n = arguments.get("n", 10)
        if not isinstance(n, int) or isinstance(n, bool):
            return _tool_error("n must be an integer")
        if projection.get_goal(mloop_dir, goal_id) is None:
            return _tool_error(f"unknown goal: {goal_id}")
        return _tool_result(projection.ledger_tail_payload(mloop_dir, goal_id, n))
    return _tool_error(f"unknown tool: {name} (this server exposes exactly 3 read-only tools)")


def handle_message(message: object, mloop_dir: Path) -> dict | None:
    """One JSON-RPC message in, one response out; notifications return None.

    Host-supplied shapes are never trusted: a non-object ``params`` (legal
    JSON, invalid JSON-RPC) gets -32602 instead of crashing the server
    (review F1); an unreadable store becomes a tool error, not a disconnect.
    """
    if not isinstance(message, dict):
        return _rpc_error(None, -32600, "request must be an object")
    method = message.get("method")
    request_id = message.get("id")
    if request_id is not None and (
        isinstance(request_id, bool) or not isinstance(request_id, (str, int, float))
    ):
        return _rpc_error(None, -32600,
                          f"id must be a string, number, or null, got {type(request_id).__name__}")
    params = message.get("params")
    if params is not None and not isinstance(params, dict):
        return _rpc_error(request_id, -32602,
                          f"params must be an object, got {type(params).__name__}")
    if method == "initialize":
        params = params or {}
        requested = params.get("protocolVersion")
        version = requested if requested in _SUPPORTED_PROTOCOL_VERSIONS else _PROTOCOL_VERSION_LATEST
        return {
            "jsonrpc": "2.0",
            "id": request_id,
            "result": {
                "protocolVersion": version,
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "mloop", "version": mloop.__version__},
            },
        }
    if method == "notifications/initialized":
        return None
    if method == "ping":
        return {"jsonrpc": "2.0", "id": request_id, "result": {}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": request_id, "result": {"tools": SUPPORTED_TOOLS}}
    if method == "tools/call":
        params = params or {}
        name = params.get("name")
        arguments = params.get("arguments") or {}
        if not isinstance(name, str) or not isinstance(arguments, dict):
            return {"jsonrpc": "2.0", "id": request_id, "result": _tool_error("tools/call needs name+arguments")}
        try:
            return {"jsonrpc": "2.0", "id": request_id, "result": call_tool(name, arguments, mloop_dir)}
        except ProjectionToolError as error:
            return {"jsonrpc": "2.0", "id": request_id, "result": _tool_error(str(error))}
        except (FileNotFoundError, sqlite3.OperationalError) as error:
            # store-level failure is a tool error too: the connection must survive
            return {"jsonrpc": "2.0", "id": request_id,
                    "result": _tool_error(f"store unreadable: {error}")}
    if request_id is not None:
        return _rpc_error(request_id, -32601, f"method not found: {method!r}")
    return None


def _rpc_error(request_id: object, code: int, message: str) -> dict:
    return {"jsonrpc": "2.0", "id": request_id, "error": {"code": code, "message": message}}


def _force_utf8_stdio() -> None:
    """MCP stdio is UTF-8 end to end (review F-1): the piped default on zh-CN
    Windows is the locale codec (gbk), which raised UnicodeEncodeError on any
    non-GBK character (killing the server with zero response bytes) and wrote
    Chinese titles as GBK bytes no UTF-8 host could parse. errors="replace"
    additionally keeps the write path non-raising for lone surrogates."""
    for stream in (sys.stdin, sys.stdout):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            reconfigure(encoding="utf-8", errors="replace")


def _handle_line(line: str, mloop_dir: Path) -> dict | None:
    """One stdin line -> one response (or None for notifications).

    The -32603 net lives here rather than in the serve() loop: one poisoned
    message must never kill the server, and extraction keeps the branch
    unit-testable without a subprocess (review F-4).
    """
    try:
        message = json.loads(line)
    except json.JSONDecodeError as error:
        return _rpc_error(None, -32700, f"parse error: {error}")
    try:
        return handle_message(message, mloop_dir)
    except Exception as error:  # noqa: BLE001 - deliberately the last-resort net: the error text is reported to the host, not swallowed
        request_id = message.get("id") if isinstance(message, dict) else None
        return _rpc_error(request_id, -32603, f"internal error: {error}")


def serve() -> None:
    """Stdio main loop: one JSON message per stdin line, one response per request."""
    _force_utf8_stdio()
    try:
        mloop_dir = _mloop_dir()
    except UsageError as error:
        # hosts launch this per session; a missing workspace must say why, then stop
        print(json.dumps({"jsonrpc": "2.0", "id": None, "error": {"code": -32000, "message": str(error)}}))
        return
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        response = _handle_line(line, mloop_dir)
        if response is not None:
            sys.stdout.write(json.dumps(response, ensure_ascii=False) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    serve()


def main() -> int:
    """Console-script entry (``mloop-mcp``): same stdio loop as ``python -I -m mloop.mcp``.

    Exists so hosts can launch the server via a PATH-resolved wrapper whose
    interpreter is the pip-installed environment itself — immune to the
    ``-I``/user-site resolution gap that breaks plain ``python -I -m mloop.mcp``
    when mloop is only in the user site-packages.
    """
    serve()
    return 0


__all__ = ["SUPPORTED_TOOLS", "ProjectionToolError", "call_tool", "handle_message", "main", "serve"]
