"""Collaboration-mode blocking and reminder messages (TASK-5).

Pure functions over CollaborationMode; blocked by tool name and by effect class.
"""

from __future__ import annotations

from mloop.messages import Message
from mloop.protocols import CollaborationMode
from mloop.types import ToolSpec


def tool_allowed(mode: CollaborationMode, spec: ToolSpec) -> bool:
    """A tool is allowed unless its name or effect class is blocked."""
    return spec.name not in mode.blocked_tools and spec.effect.value not in mode.blocked_effects


def allowed_specs(mode: CollaborationMode, specs: list[ToolSpec]) -> list[ToolSpec]:
    return [spec for spec in specs if tool_allowed(mode, spec)]


def mode_prompt_message(mode: CollaborationMode) -> Message:
    """Developer instructions wrapped in <system-reminder>, hidden from the wire."""
    text = f"<system-reminder>{mode.developer_instructions}</system-reminder>"
    return Message.internal(text)
