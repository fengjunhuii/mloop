"""AC-M3-3 (F6.3): the MCP server exposes exactly 3 read-only tools and they
work over real stdio against fixture data.

Unit: message handling (initialize echo, notifications, ping, unknown method
-32601, tool argument errors). Subprocess leg: `python -I -m mloop.mcp` in the
fixture workspace answers initialize/tools/list/tools/call over stdin/stdout
exactly the way a host (Claude Code / Codex CLI) drives it.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from helpers_m3 import REPO_ROOT, build_workspace, cli_json
from mloop.mcp import SUPPORTED_TOOLS, ProjectionToolError, _handle_line, call_tool, handle_message

EXPECTED_TOOLS = {"should_run", "goal_status", "ledger_tail"}


def test_tool_list_is_exactly_three_readonly() -> None:
    names = [tool["name"] for tool in SUPPORTED_TOOLS]
    assert len(names) == 3 and set(names) == EXPECTED_TOOLS, \
        f"AC-M3-3: tools must be exactly {sorted(EXPECTED_TOOLS)}, got {names}"
    for tool in SUPPORTED_TOOLS:
        assert tool["inputSchema"]["type"] == "object"
        assert tool.get("description")


def _mloop_dir_of(workspace: Path) -> Path:
    return workspace / ".mloop"


def test_initialize_echoes_client_version() -> None:
    response = handle_message(
        {"jsonrpc": "2.0", "id": 1, "method": "initialize",
         "params": {"protocolVersion": "2024-11-05", "capabilities": {}, "clientInfo": {"name": "x"}}},
        Path("."),
    )
    assert response["result"]["protocolVersion"] == "2024-11-05"
    assert response["result"]["serverInfo"]["name"] == "mloop"
    fallback = handle_message({"jsonrpc": "2.0", "id": 2, "method": "initialize", "params": {}}, Path("."))
    assert isinstance(fallback["result"]["protocolVersion"], str)


def test_ac_m4_14_unknown_version_gets_server_latest_not_echo() -> None:
    for bogus in ("9.9.9-garbage", 123, {"evil": "dict"}, None):
        response = handle_message(
            {"jsonrpc": "2.0", "id": 1, "method": "initialize",
             "params": {"protocolVersion": bogus}},
            Path("."),
        )
        assert response["result"]["protocolVersion"] == "2025-06-18", f"bogus={bogus!r}"


def test_ac_m5_4_three_supported_versions_each_echoed() -> None:
    # AC-M5-4: the support set grew to three revisions; each legal version is
    # echoed back exactly, out-of-set still negotiates to latest (AC-M4-14
    # behavior must not regress).
    from mloop.mcp import _SUPPORTED_PROTOCOL_VERSIONS

    assert _SUPPORTED_PROTOCOL_VERSIONS == ("2024-11-05", "2025-03-26", "2025-06-18")
    for version in _SUPPORTED_PROTOCOL_VERSIONS:
        response = handle_message(
            {"jsonrpc": "2.0", "id": 1, "method": "initialize",
             "params": {"protocolVersion": version}},
            Path("."),
        )
        assert response["result"]["protocolVersion"] == version, f"version={version!r}"


def test_ac_m4_14_invalid_id_types_get_32600() -> None:
    for bad_id in (["list"], {"dict": 1}, True):
        response = handle_message(
            {"jsonrpc": "2.0", "id": bad_id, "method": "ping"}, Path(".")
        )
        assert response["error"]["code"] == -32600, f"bad_id={bad_id!r}"
        assert response["id"] is None  # invalid id cannot be echoed back
    for good_id in ("str-id", 7, 1.5):
        response = handle_message({"jsonrpc": "2.0", "id": good_id, "method": "ping"}, Path("."))
        assert response["result"] == {} and response["id"] == good_id


def test_stdio_subprocess_protocol_tolerance(tmp_path, monkeypatch) -> None:
    # AC-M4-14 B3: real stdio probe, three forms over one process -
    # supported version echoes, bogus version gets server latest, weird id
    # gets -32600 and cannot crash or hang the connection.
    workspace, _goal_id = build_workspace(tmp_path, monkeypatch)
    requests = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize",
         "params": {"protocolVersion": "2024-11-05", "capabilities": {}, "clientInfo": {"name": "probe"}}},
        {"jsonrpc": "2.0", "id": 2, "method": "initialize",
         "params": {"protocolVersion": "0.0.0-not-real", "capabilities": {}, "clientInfo": {"name": "probe"}}},
        {"jsonrpc": "2.0", "id": {"weird": ["id"]}, "method": "ping"},
        {"jsonrpc": "2.0", "id": 3, "method": "ping"},
    ]
    stdin = "\n".join(json.dumps(message) for message in requests) + "\n"
    completed = subprocess.run(
        [sys.executable, "-m", "mloop.mcp"],
        input=stdin.encode("utf-8"),
        capture_output=True,
        cwd=workspace,
        env=_mcp_env(),
        timeout=120,
        check=False,
    )
    assert completed.returncode == 0, completed.stderr.decode("utf-8", "replace")
    lines = [line for line in completed.stdout.decode("utf-8").splitlines() if line.strip()]
    assert len(lines) == 4, f"expected 4 responses, got {len(lines)}"
    r1, r2, r_weird, r3 = (json.loads(line) for line in lines)
    assert r1["id"] == 1 and r1["result"]["protocolVersion"] == "2024-11-05"
    assert r2["id"] == 2 and r2["result"]["protocolVersion"] == "2025-06-18"
    assert r_weird["id"] is None and r_weird["error"]["code"] == -32600
    assert r3["id"] == 3 and r3["result"] == {}


def test_notifications_silence_and_unknown_method() -> None:
    assert handle_message({"jsonrpc": "2.0", "method": "notifications/initialized"}, Path(".")) is None
    assert handle_message({"jsonrpc": "2.0", "id": 3, "method": "ping"}, Path("."))["result"] == {}
    error = handle_message({"jsonrpc": "2.0", "id": 4, "method": "prompts/list"}, Path("."))
    assert error["error"]["code"] == -32601
    garbage = handle_message("not-an-object", Path("."))
    assert garbage["error"]["code"] == -32600


def test_tool_calls_against_fixture(tmp_path, monkeypatch) -> None:
    workspace, goal_id = build_workspace(tmp_path, monkeypatch)
    mloop_dir = _mloop_dir_of(workspace)

    # the fixture leaves a pending approval -> the gate must refuse (D-10)
    gate = call_tool("should_run", {"goal_id": goal_id}, mloop_dir)
    payload = json.loads(gate["content"][0]["text"])
    assert payload["should_run"] is False and "pending" in payload["reason"]

    from mloop.storage import Store
    store = Store(mloop_dir / "mloop.db")
    try:
        pending = store.list_approvals(pending_only=True)
        assert pending, "fixture must leave a pending approval"
        store.decide_approval(pending[0]["approval_id"], "approved", "test")
    finally:
        store.close()

    gate = call_tool("should_run", {"goal_id": goal_id}, mloop_dir)
    assert gate["isError"] is False
    payload = json.loads(gate["content"][0]["text"])
    assert payload["should_run"] is True and payload["status"] == "running"

    status = call_tool("goal_status", {"goal_id": goal_id}, mloop_dir)
    status_payload = json.loads(status["content"][0]["text"])
    assert status_payload["iterations"] > 0
    assert status_payload["calibration"]["computable"] is True

    tail = call_tool("ledger_tail", {"goal_id": goal_id, "n": 2}, mloop_dir)
    tail_payload = json.loads(tail["content"][0]["text"])
    assert tail_payload["n"] == 2 and len(tail_payload["rows"]) == 2
    clamped = json.loads(call_tool("ledger_tail", {"goal_id": goal_id, "n": 500}, mloop_dir)["content"][0]["text"])
    assert clamped["n"] == 100
    # review F-2 (r5): n<=0 clamps to an EMPTY tail - rows[-0:] is the whole
    # list in Python, so the old slice form returned the full ledger here
    for bad_n in (0, -3):
        clamped_low = json.loads(
            call_tool("ledger_tail", {"goal_id": goal_id, "n": bad_n}, mloop_dir)["content"][0]["text"]
        )
        assert clamped_low["n"] == 0 and clamped_low["rows"] == []


def _mcp_env() -> dict:
    # dev checkouts have no installed package: put src/ on the child's path
    # (production launches use -I against a pip-installed mloop instead)
    env = dict(os.environ)
    env["PYTHONPATH"] = str(REPO_ROOT / "src")
    return env


def test_tool_errors_are_isError_not_crashes(tmp_path, monkeypatch) -> None:
    workspace, _goal_id = build_workspace(tmp_path, monkeypatch)
    mloop_dir = _mloop_dir_of(workspace)
    unknown = call_tool("should_run", {"goal_id": "nope"}, mloop_dir)
    assert unknown["isError"] is True
    with pytest.raises(ProjectionToolError):
        call_tool("should_run", {}, mloop_dir)
    bad_n = call_tool("ledger_tail", {"goal_id": "nope", "n": "ten"}, mloop_dir)
    assert bad_n["isError"] is True
    unknown_tool = call_tool("write_file", {"goal_id": "x"}, mloop_dir)
    assert unknown_tool["isError"] is True and "exactly 3" in unknown_tool["content"][0]["text"]


def test_stdio_subprocess_full_handshake(tmp_path, monkeypatch) -> None:
    workspace, goal_id = build_workspace(tmp_path, monkeypatch)
    requests = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize",
         "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "host-smoke"}}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "should_run", "arguments": {"goal_id": goal_id}}},
        {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "goal_status", "arguments": {"goal_id": goal_id}}},
        {"jsonrpc": "2.0", "id": 5, "method": "tools/call", "params": {"name": "ledger_tail", "arguments": {"goal_id": goal_id, "n": 3}}},
    ]
    stdin = "\n".join(json.dumps(message) for message in requests) + "\n"
    # no -I here only because the dev checkout has no installed package; the
    # isolated -I invocation is the documented production launch (pip install)
    completed = subprocess.run(
        [sys.executable, "-m", "mloop.mcp"],
        input=stdin.encode("utf-8"),
        capture_output=True,
        cwd=workspace,
        env=_mcp_env(),
        timeout=120,
        check=False,
    )
    assert completed.returncode == 0, completed.stderr.decode("utf-8", "replace")
    lines = [line for line in completed.stdout.decode("utf-8").splitlines() if line.strip()]
    # notifications produce no response: 5 responses for 5 requests with ids
    assert len(lines) == 5, f"expected 5 responses, got {len(lines)}"
    responses = {json.loads(line)["id"]: json.loads(line) for line in lines}
    assert responses[1]["result"]["protocolVersion"] == "2025-06-18"
    tools = responses[2]["result"]["tools"]
    assert len(tools) == 3 and {tool["name"] for tool in tools} == EXPECTED_TOOLS
    gate = json.loads(responses[3]["result"]["content"][0]["text"])
    # fixture leaves a pending approval: the gate refuses (D-10), over real stdio
    assert gate["should_run"] is False and "pending" in gate["reason"]
    status = json.loads(responses[4]["result"]["content"][0]["text"])
    assert status["iterations"] >= 5
    tail = json.loads(responses[5]["result"]["content"][0]["text"])
    assert len(tail["rows"]) == 3


def test_stdio_subprocess_utf8_roundtrip(tmp_path, monkeypatch) -> None:
    # review F-1 (r5): piped stdio on zh-CN Windows defaults to the locale
    # codec (gbk) - an emoji title killed the server (exit 1, zero response
    # bytes) and Chinese titles came back as GBK bytes no UTF-8 host could
    # parse. serve() must force UTF-8 on both pipe ends.
    workspace, goal_id = build_workspace(tmp_path, monkeypatch)
    unicode_goal = cli_json(["--json", "goal", "new", "--title", "🚀 中文 título", "--eval", "demo-fix"])["goal_id"]
    requests = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/call",
         "params": {"name": "goal_status", "arguments": {"goal_id": unicode_goal}}},
        {"jsonrpc": "2.0", "id": 3, "method": "tools/call",
         "params": {"name": "goal_status", "arguments": {"goal_id": goal_id}}},
        # non-ASCII in a request parameter: the error text echoes the goal_id,
        # proving stdin decoded the UTF-8 bytes correctly (not as gbk mojibake)
        {"jsonrpc": "2.0", "id": 4, "method": "tools/call",
         "params": {"name": "should_run", "arguments": {"goal_id": "未知⚠"}}},
    ]
    stdin = "\n".join(json.dumps(message) for message in requests) + "\n"
    completed = subprocess.run(
        [sys.executable, "-m", "mloop.mcp"],
        input=stdin.encode("utf-8"),
        capture_output=True,
        cwd=workspace,
        env=_mcp_env(),
        timeout=120,
        check=False,
    )
    assert completed.returncode == 0, completed.stderr.decode("utf-8", "replace")
    lines = [line for line in completed.stdout.decode("utf-8").splitlines() if line.strip()]
    assert len(lines) == 4, f"expected 4 responses, got {len(lines)}"
    responses = {json.loads(line)["id"]: json.loads(line) for line in lines}
    unicode_status = json.loads(responses[2]["result"]["content"][0]["text"])
    assert unicode_status["title"] == "🚀 中文 título"
    ascii_status = json.loads(responses[3]["result"]["content"][0]["text"])
    assert ascii_status["title"] == "m3 board fixture"
    unknown = responses[4]
    assert unknown["result"]["isError"] is True
    assert "未知⚠" in unknown["result"]["content"][0]["text"]


def test_stdio_parse_error_answers_then_survives(tmp_path, monkeypatch) -> None:
    # review F-4 (r5): contract promises -32700 for a malformed JSON line and
    # that the server keeps answering - neither had a failing-capable test
    workspace, _goal_id = build_workspace(tmp_path, monkeypatch)
    stdin = '{bad json\n{"jsonrpc": "2.0", "id": 1, "method": "ping"}\n'
    completed = subprocess.run(
        [sys.executable, "-m", "mloop.mcp"],
        input=stdin.encode("utf-8"),
        capture_output=True,
        cwd=workspace,
        env=_mcp_env(),
        timeout=120,
        check=False,
    )
    assert completed.returncode == 0, completed.stderr.decode("utf-8", "replace")
    lines = [json.loads(line) for line in completed.stdout.decode("utf-8").splitlines() if line.strip()]
    assert len(lines) == 2, "server must answer the parse error and the next request"
    assert lines[0]["error"]["code"] == -32700
    assert lines[1]["id"] == 1 and lines[1]["result"] == {}


def test_unexpected_tool_exception_is_32603_with_id_echo(monkeypatch) -> None:
    # review F-4 (r5): the -32603 branch (contract: internal error, id echoed,
    # process does not exit) had zero coverage
    def boom(_mloop_dir: object, _goal_id: object) -> None:
        raise RuntimeError("synthetic failure")

    monkeypatch.setattr("mloop.projection.should_run_payload", boom)
    response = _handle_line(
        json.dumps({"jsonrpc": "2.0", "id": 7, "method": "tools/call",
                    "params": {"name": "should_run", "arguments": {"goal_id": "whatever"}}}),
        Path("."),
    )
    assert response["id"] == 7
    assert response["error"]["code"] == -32603
    assert "synthetic failure" in response["error"]["message"]


def test_stdio_subprocess_without_workspace_reports_error(tmp_path) -> None:
    completed = subprocess.run(
        [sys.executable, "-m", "mloop.mcp"],
        input=b'{"jsonrpc":"2.0","id":1,"method":"tools/list"}\n',
        capture_output=True,
        cwd=tmp_path,
        env=_mcp_env(),
        timeout=60,
        check=False,
    )
    assert completed.returncode == 0
    payload = json.loads(completed.stdout.decode("utf-8").splitlines()[0])
    assert payload["error"]["code"] == -32000


def test_malformed_params_get_error_response_not_crash(tmp_path, monkeypatch) -> None:
    # review F1: a non-object params (legal JSON, invalid JSON-RPC for these
    # methods) must come back as -32602, and the server must keep answering
    workspace, _goal_id = build_workspace(tmp_path, monkeypatch)
    requests = [
        {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": [1, 2]},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": "oops"},
        {"jsonrpc": "2.0", "id": 3, "method": "ping"},
    ]
    stdin = "\n".join(json.dumps(message) for message in requests) + "\n"
    completed = subprocess.run(
        [sys.executable, "-m", "mloop.mcp"],
        input=stdin.encode("utf-8"),
        capture_output=True,
        cwd=workspace,
        env=_mcp_env(),
        timeout=120,
        check=False,
    )
    assert completed.returncode == 0, completed.stderr.decode("utf-8", "replace")
    lines = [json.loads(line) for line in completed.stdout.decode("utf-8").splitlines() if line.strip()]
    assert len(lines) == 3, "server must answer every request and survive"
    responses = {message["id"]: message for message in lines}
    assert responses[1]["error"]["code"] == -32602
    assert responses[2]["error"]["code"] == -32602
    assert responses[3]["result"] == {}  # still alive after the malformed pair


def test_unreadable_store_is_tool_error_not_crash(tmp_path, monkeypatch) -> None:
    # review F1/F5: a missing mloop.db surfaces as isError (never a traceback
    # out of handle_message); open_ro fails fast instead of retrying 12 times
    workspace, _goal_id = build_workspace(tmp_path, monkeypatch)
    mloop_dir = _mloop_dir_of(workspace)
    (mloop_dir / "mloop.db").unlink()
    response = handle_message(
        {"jsonrpc": "2.0", "id": 9, "method": "tools/call",
         "params": {"name": "goal_status", "arguments": {"goal_id": "whatever"}}},
        mloop_dir,
    )
    assert response["id"] == 9
    assert response["result"]["isError"] is True
    assert "store unreadable" in response["result"]["content"][0]["text"]
