"""AC-M3-2/AC-M3-4 automatable legs: host integration artifacts are structurally
valid and reference exactly the MCP surface the server exposes.

The host-session legs (install into a real Claude Code / Codex session and
smoke /mloop + the tools there) are documented in integrations/*/README.md and
stay with the human - this file pins everything machine-checkable.
"""

import json
import tomllib
from pathlib import Path

from mloop.mcp import SUPPORTED_TOOLS

REPO_ROOT = Path(__file__).resolve().parents[1]
CC_ROOT = REPO_ROOT / "integrations" / "claude-code"
CODEX_ROOT = REPO_ROOT / "integrations" / "codex"

EXPECTED_TOOL_NAMES = {"should_run", "goal_status", "ledger_tail"}


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def test_claude_plugin_manifest_declares_the_mcp_server() -> None:
    manifest = json.loads(_read(CC_ROOT / ".claude-plugin" / "plugin.json"))
    assert manifest["name"] == "mloop"
    servers = manifest["mcpServers"]
    assert set(servers) == {"mloop"}
    server = servers["mloop"]
    assert server["command"] == "mloop-mcp"
    assert server["args"] == []


def test_standalone_mcp_json_matches_plugin_manifest() -> None:
    standalone = json.loads(_read(CC_ROOT / ".mcp.json"))
    manifest = json.loads(_read(CC_ROOT / ".claude-plugin" / "plugin.json"))
    assert standalone["mcpServers"] == manifest["mcpServers"], \
        "plugin.json and .mcp.json must declare the identical server"


def test_command_and_skill_files_have_frontmatter() -> None:
    command = _read(CC_ROOT / "commands" / "mloop.md")
    assert command.startswith("---\n") and "description:" in command.split("---")[1]
    assert "should_run" in command and "goal_status" in command and "ledger_tail" in command
    skill = _read(CC_ROOT / "skills" / "mloop-loop" / "SKILL.md")
    frontmatter = skill.split("---")[1]
    assert "name: mloop-loop" in frontmatter
    assert "description:" in frontmatter
    for tool in EXPECTED_TOOL_NAMES:
        assert tool in skill


def test_codex_snippet_declares_the_same_server() -> None:
    snippet = tomllib.loads(_read(CODEX_ROOT / "config-snippet.toml"))
    server = snippet["mcp_servers"]["mloop"]
    assert server["command"] == "mloop-mcp"
    assert server["args"] == []
    plugin = json.loads(_read(CC_ROOT / ".claude-plugin" / "plugin.json"))["mcpServers"]["mloop"]
    assert tuple(server["args"]) == tuple(plugin["args"])


def test_host_artifacts_reference_exactly_the_server_tools() -> None:
    server_names = {tool["name"] for tool in SUPPORTED_TOOLS}
    assert server_names == EXPECTED_TOOL_NAMES
    codex_readme = _read(CODEX_ROOT / "README.md")
    assert "goal_status" in codex_readme and "should_run" in codex_readme
