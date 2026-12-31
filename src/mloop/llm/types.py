"""Neutral LLM request/response/stream types."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum

from mloop.messages import ContentPart, Message
from mloop.types import TokenUsage, ToolSpec


class StopReason(str, Enum):
    """Provider-normalized stop reasons (six-value set)."""

    END_TURN = "end_turn"
    TOOL_USE = "tool_use"
    MAX_TOKENS = "max_tokens"
    STOP_SEQUENCE = "stop_sequence"
    CONTENT_FILTER = "content_filter"
    ERROR = "error"


@dataclass(frozen=True)
class PromptCacheSpec:
    """Neutral prompt-cache hint; providers map it to their own mechanics."""

    cache_tools: bool = False
    cache_system: bool = False
    message_index: int | None = None
    ttl: str | None = None


@dataclass(frozen=True)
class LLMRequest:
    """One model call. system is a top-level field; tools carry ToolSpec."""

    model: str
    messages: list[Message]
    system: str | None = None
    tools: list[ToolSpec] = field(default_factory=list)
    temperature: float | None = None
    max_tokens: int | None = None
    stream: bool = False
    extra: dict = field(default_factory=dict)
    cache: PromptCacheSpec | None = None


@dataclass(frozen=True)
class LLMResponse:
    """One model reply. raw keeps the provider payload for diagnostics."""

    parts: tuple[ContentPart, ...]
    stop_reason: StopReason
    usage: TokenUsage
    raw: dict = field(default_factory=dict)
    reasoning: str | None = None
    reasoning_blocks: list[dict] = field(default_factory=list)


@dataclass(frozen=True)
class TextDelta:
    text: str


@dataclass(frozen=True)
class ToolCallDelta:
    index: int
    id: str | None = None
    name: str | None = None
    arguments_delta: str = ""


@dataclass(frozen=True)
class MessageDone:
    response: LLMResponse


LLMStreamEvent = TextDelta | ToolCallDelta | MessageDone
