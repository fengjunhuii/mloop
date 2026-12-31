"""Agent facade: assemble the kernel from plain parts (TASK-6)."""

from __future__ import annotations

from mloop.budget import IterationBudget
from mloop.events import TurnResult
from mloop.loop import AgentLoop, LoopConfig
from mloop.messages import Message
from mloop.protocols import (
    EventSink,
    ModelClient,
    NoopToolDispatcher,
    StaticSystemPrompt,
    ToolDispatcher,
)
from mloop.tools import ToolRegistry


class Agent:
    """Convenience assembly: model + optional tool registry + system prompt."""

    def __init__(
        self,
        *,
        model: ModelClient,
        model_name: str = "mloop",
        system: str = "",
        registry: ToolRegistry | None = None,
        budget: IterationBudget | None = None,
        config: LoopConfig | None = None,
        sink: EventSink | None = None,
    ) -> None:
        self._model = model
        self._model_name = model_name
        self._system = system
        self._registry = registry
        self._budget = budget
        self._config = config
        self._sink = sink

    def _dispatcher(self) -> ToolDispatcher:
        if self._registry is None:
            return NoopToolDispatcher()
        return self._registry.dispatcher()

    def run(self, task: str) -> TurnResult:
        loop = AgentLoop(
            model=self._model,
            dispatcher=self._dispatcher(),
            system_prompt=StaticSystemPrompt(self._system),
            sink=self._sink,
            budget=self._budget,
            config=self._config if self._config is not None else LoopConfig(model_name=self._model_name),
        )
        return loop.run([Message.user(task)])
