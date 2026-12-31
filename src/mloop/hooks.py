"""AgentHooks: six hook points plus composite merging (TASK-6)."""

from __future__ import annotations


class AgentHooks:
    """No-op base; override the points you need. Hooks observe, never steer."""

    def on_loop_start(self, info: dict) -> None: ...
    def on_turn_start(self, info: dict) -> None: ...
    def on_tool_start(self, info: dict) -> None: ...
    def on_tool_end(self, info: dict) -> None: ...
    def on_turn_end(self, info: dict) -> None: ...
    def on_loop_end(self, info: dict) -> None: ...


class CompositeHooks(AgentHooks):
    """Fan-out to several hook objects in order."""

    def __init__(self, hooks: list[AgentHooks]) -> None:
        self._hooks = list(hooks)

    def _each(self, name: str, info: dict) -> None:
        for hook in self._hooks:
            getattr(hook, name)(info)

    def on_loop_start(self, info: dict) -> None:
        self._each("on_loop_start", info)

    def on_turn_start(self, info: dict) -> None:
        self._each("on_turn_start", info)

    def on_tool_start(self, info: dict) -> None:
        self._each("on_tool_start", info)

    def on_tool_end(self, info: dict) -> None:
        self._each("on_tool_end", info)

    def on_turn_end(self, info: dict) -> None:
        self._each("on_turn_end", info)

    def on_loop_end(self, info: dict) -> None:
        self._each("on_loop_end", info)
