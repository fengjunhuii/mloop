"""Core value types: tool specs, effect classes, token usage."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class ToolEffect(str, Enum):
    """Side-effect classes; collaboration rules may block by name and by effect."""

    READ_ONLY = "read_only"
    CACHE_WRITE = "cache_write"
    REPO_MUTATING = "repo_mutating"
    EXTERNAL_MUTATING = "external_mutating"
    AGENT_CONTROL = "agent_control"


@dataclass(frozen=True)
class ToolSpec:
    """Declaration of a tool the model may call."""

    name: str
    description: str = ""
    parameters: dict = field(default_factory=dict)
    effect: ToolEffect = ToolEffect.READ_ONLY


@dataclass(frozen=True)
class TokenUsage:
    """Provider-normalized token counters."""

    input_tokens: int = 0
    output_tokens: int = 0

    def add(self, other: TokenUsage) -> TokenUsage:
        return TokenUsage(
            input_tokens=self.input_tokens + other.input_tokens,
            output_tokens=self.output_tokens + other.output_tokens,
        )
