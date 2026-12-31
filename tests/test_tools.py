"""TASK-5 B1-B4: registry, envelopes, effects, collaboration blocking."""

import pytest

from mloop.collaboration import allowed_specs, mode_prompt_message, tool_allowed
from mloop.errors import WaitingForUserInput
from mloop.protocols import CollaborationMode
from mloop.tools import RegistryToolDispatcher, ToolRegistry
from mloop.types import ToolEffect, ToolSpec


def _registry() -> ToolRegistry:
    registry = ToolRegistry()

    @registry.tool(ToolSpec(name="read_file", description="read", effect=ToolEffect.READ_ONLY))
    def read_file(arguments: dict) -> dict:
        return {"path": arguments["path"], "bytes": 3}

    @registry.tool(ToolSpec(name="write_file", description="write", effect=ToolEffect.REPO_MUTATING))
    def write_file(arguments: dict) -> dict:
        if arguments.get("boom"):
            raise RuntimeError("boom during write")
        return {"written": arguments["path"]}

    @registry.tool(ToolSpec(name="ask_human", effect=ToolEffect.AGENT_CONTROL))
    def ask_human(arguments: dict) -> dict:
        raise WaitingForUserInput("need decision", {"options": ["a", "b"]})

    return registry


def test_b1_register_decorator_and_duplicate_name_rejected() -> None:
    registry = _registry()
    names = [spec.name for spec in registry.specs()]
    assert names == ["read_file", "write_file", "ask_human"]
    with pytest.raises(ValueError, match="duplicate tool name"):
        registry.register(ToolSpec(name="read_file"), lambda args: None)


def test_b2_dispatch_success_envelope_exact_shape() -> None:
    dispatcher = RegistryToolDispatcher(_registry())
    envelope = dispatcher.dispatch("read_file", {"path": "a.txt"})
    assert envelope == {"ok": True, "tool": "read_file", "result": {"path": "a.txt", "bytes": 3}}


def test_b2_dispatch_failure_envelope_exact_shape() -> None:
    dispatcher = RegistryToolDispatcher(_registry())
    envelope = dispatcher.dispatch("write_file", {"path": "x", "boom": True})
    assert envelope == {"ok": False, "error": "boom during write", "error_type": "RuntimeError"}


def test_b2_dispatch_unknown_tool_envelope() -> None:
    dispatcher = RegistryToolDispatcher(_registry())
    assert dispatcher.dispatch("nope", {}) == {
        "ok": False,
        "error": "unknown tool: nope",
        "error_type": "unknown_tool",
    }


def test_b4_waiting_for_user_input_propagates_through_dispatch() -> None:
    dispatcher = RegistryToolDispatcher(_registry())
    with pytest.raises(WaitingForUserInput):
        dispatcher.dispatch("ask_human", {})


def test_b3_five_effect_classes_complete() -> None:
    assert {effect.value for effect in ToolEffect} == {
        "read_only",
        "cache_write",
        "repo_mutating",
        "external_mutating",
        "agent_control",
    }


def test_b3_spec_lookup_by_name() -> None:
    registry = _registry()
    tool = registry.get("write_file")
    assert tool is not None
    assert tool.spec.effect == ToolEffect.REPO_MUTATING
    assert registry.get("missing") is None


def test_b4_tool_allowed_blocks_by_name_and_effect() -> None:
    mode = CollaborationMode(
        name="restricted",
        blocked_tools=frozenset(["ask_human"]),
        blocked_effects=frozenset(["repo_mutating"]),
    )
    read_spec = ToolSpec(name="read_file", effect=ToolEffect.READ_ONLY)
    write_spec = ToolSpec(name="write_file", effect=ToolEffect.REPO_MUTATING)
    human_spec = ToolSpec(name="ask_human", effect=ToolEffect.AGENT_CONTROL)
    assert tool_allowed(mode, read_spec) is True
    assert tool_allowed(mode, write_spec) is False  # blocked by effect class
    assert tool_allowed(mode, human_spec) is False  # blocked by name
    assert [spec.name for spec in allowed_specs(mode, [read_spec, write_spec, human_spec])] == ["read_file"]


def test_b4_mode_prompt_message_wraps_system_reminder_and_hidden() -> None:
    mode = CollaborationMode(name="m", developer_instructions="stay read-only this turn")
    message = mode_prompt_message(mode)
    assert message.hidden is True
    assert message.text() == "<system-reminder>stay read-only this turn</system-reminder>"
