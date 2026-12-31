"""Tool registry and JSON-envelope dispatch (TASK-5, ITEM-8).

Every dispatch result crosses to the model as the exact envelope:
success {"ok": true, "tool", "result"} / failure {"ok": false, "error", "error_type"}.
WaitingForUserInput is never swallowed into an envelope - it must reach the
loop so it can end the turn as a waiting outcome.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from mloop.errors import WaitingForUserInput
from mloop.types import ToolEffect, ToolSpec

Handler = Callable[[dict], Any]


class Tool:
    """One registered tool: declaration plus handler."""

    def __init__(self, spec: ToolSpec, handler: Handler) -> None:
        self.spec = spec
        self.handler = handler


class ToolRegistry:
    """Registry with decorator-style registration and duplicate-name guard."""

    def __init__(self) -> None:
        self._tools: dict[str, Tool] = {}

    def register(self, spec: ToolSpec, handler: Handler) -> Tool:
        if spec.name in self._tools:
            raise ValueError(f"duplicate tool name: {spec.name}")
        tool = Tool(spec=spec, handler=handler)
        self._tools[spec.name] = tool
        return tool

    def tool(self, spec: ToolSpec) -> Callable[[Handler], Tool]:
        """Decorator form: @registry.tool(ToolSpec(...))."""

        def decorator(handler: Handler) -> Tool:
            return self.register(spec, handler)

        return decorator

    def get(self, name: str) -> Tool | None:
        return self._tools.get(name)

    def specs(self) -> list[ToolSpec]:
        return [tool.spec for tool in self._tools.values()]

    def dispatcher(self) -> RegistryToolDispatcher:
        return RegistryToolDispatcher(self)


class RegistryToolDispatcher:
    """ToolDispatcher port over a ToolRegistry."""

    def __init__(self, registry: ToolRegistry) -> None:
        self._registry = registry

    def specs(self) -> list[ToolSpec]:
        return self._registry.specs()

    def dispatch(self, name: str, arguments: dict) -> dict:
        tool = self._registry.get(name)
        if tool is None:
            return {"ok": False, "error": f"unknown tool: {name}", "error_type": "unknown_tool"}
        try:
            result = tool.handler(arguments)
        except WaitingForUserInput:
            raise
        except Exception as error:  # noqa: BLE001 - containment IS the contract: tool failures become envelopes
            return {"ok": False, "error": str(error), "error_type": type(error).__name__}
        return {"ok": True, "tool": name, "result": result}


__all__ = ["RegistryToolDispatcher", "Tool", "ToolEffect", "ToolRegistry"]
