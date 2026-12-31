"""Injection protocols (port-adapter boundaries) with Noop/Static defaults.

The kernel only imports these protocols, never concrete adapters.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass, field
from typing import Protocol, runtime_checkable

from mloop.errors import ModelCallError
from mloop.llm.types import LLMRequest, LLMResponse, LLMStreamEvent
from mloop.messages import Message
from mloop.types import ToolSpec


@runtime_checkable
class ModelClient(Protocol):
    """Port to a model. Implementations: wire clients, test fakes."""

    def complete(self, request: LLMRequest) -> LLMResponse: ...

    def stream(self, request: LLMRequest) -> Iterator[LLMStreamEvent]: ...


class NoopModelClient:
    """Safe default: every call fails loudly, kernel stays testable un-wired."""

    def complete(self, request: LLMRequest) -> LLMResponse:
        raise ModelCallError("no model client configured")

    def stream(self, request: LLMRequest) -> Iterator[LLMStreamEvent]:
        raise ModelCallError("no model client configured")
        yield from ()  # pragma: no cover - makes this a generator


@runtime_checkable
class ToolDispatcher(Protocol):
    """Port to the tool surface the model may call."""

    def specs(self) -> Sequence[ToolSpec]: ...

    def dispatch(self, name: str, arguments: dict) -> dict: ...


class NoopToolDispatcher:
    """Default: no tools available."""

    def specs(self) -> Sequence[ToolSpec]:
        return ()

    def dispatch(self, name: str, arguments: dict) -> dict:
        return {"ok": False, "error": f"unknown tool: {name}", "error_type": "unknown_tool"}


@runtime_checkable
class SystemPromptProvider(Protocol):
    """Port that builds the system prompt."""

    def build(self) -> str: ...


class StaticSystemPrompt:
    """Default: a fixed (possibly empty) prompt."""

    def __init__(self, text: str = "") -> None:
        self.text = text

    def build(self) -> str:
        return self.text


@runtime_checkable
class CacheStrategy(Protocol):
    """Port for provider prompt-cache preparation and usage accounting."""

    def prepare(self, request: LLMRequest) -> LLMRequest: ...

    def extract_usage(self, response: LLMResponse) -> dict: ...


class NoopCacheStrategy:
    """Default: pass-through, no cache accounting."""

    def prepare(self, request: LLMRequest) -> LLMRequest:
        return request

    def extract_usage(self, response: LLMResponse) -> dict:
        return {}


@dataclass(frozen=True)
class CollaborationMode:
    """Mechanism (not policy): blocked names/effects + developer instructions."""

    name: str
    developer_instructions: str = ""
    blocked_tools: frozenset[str] = field(default_factory=frozenset)
    blocked_effects: frozenset[str] = field(default_factory=frozenset)


DEFAULT_COLLABORATION_MODE = CollaborationMode(name="default")


@runtime_checkable
class EventSink(Protocol):
    """Port receiving structured loop events (dict payloads, open schema)."""

    def emit(self, event: dict) -> None: ...


class ListEventSink:
    """Collect events in a list (tests and simple callers)."""

    def __init__(self) -> None:
        self.events: list[dict] = []

    def emit(self, event: dict) -> None:
        self.events.append(event)


InterruptCheck = Callable[[], bool]


def visible_messages(messages: Sequence[Message]) -> list[Message]:
    """Filter hidden (internal) messages before provider serialization."""
    return [m for m in messages if not m.hidden]
