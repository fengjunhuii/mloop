"""Core value types: tool specs, effect classes, token usage, id generation."""

from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field
from enum import Enum


def new_uuid_v7() -> str:
    """RFC 9562 UUIDv7 (stdlib gains uuid7 only in 3.14; 3.12 builds it here)."""
    ts_ms = time.time_ns() // 1_000_000
    rand = uuid.uuid4().bytes
    value = (
        ts_ms.to_bytes(6, "big")
        + bytes([(rand[6] & 0x0F) | 0x70])
        + rand[7:8]
        + bytes([(rand[8] & 0x3F) | 0x80])
        + rand[9:16]
    )
    return str(uuid.UUID(bytes=value))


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
