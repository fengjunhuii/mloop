"""Neutral conversation model: Message plus four content parts.

Provider wire shapes never leak into these types (spec principle A2).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

Role = Literal["system", "user", "assistant", "tool"]


@dataclass(frozen=True)
class TextPart:
    text: str


@dataclass(frozen=True)
class ImagePart:
    """Image input by URL or base64 data, exactly one of the two."""

    url: str | None = None
    data: str | None = None
    media_type: str = "image/png"

    def __post_init__(self) -> None:
        if (self.url is None) == (self.data is None):
            raise ValueError("ImagePart requires exactly one of url or data")


@dataclass(frozen=True)
class ToolCallPart:
    """A model-issued tool call. arguments is structured (never a JSON string)."""

    id: str
    name: str
    arguments: dict
    raw_arguments: str | None = None


@dataclass(frozen=True)
class ToolResultPart:
    call_id: str
    content: str
    is_error: bool = False


ContentPart = TextPart | ImagePart | ToolCallPart | ToolResultPart


@dataclass(frozen=True)
class Message:
    """One conversation turn. internal() messages stay hidden from providers."""

    role: Role
    parts: tuple[ContentPart, ...]
    hidden: bool = False
    metadata: dict = field(default_factory=dict)

    @staticmethod
    def system(text: str) -> Message:
        return Message(role="system", parts=(TextPart(text),))

    @staticmethod
    def user(text: str) -> Message:
        return Message(role="user", parts=(TextPart(text),))

    @staticmethod
    def user_with_images(text: str, images: list[ImagePart]) -> Message:
        return Message(role="user", parts=(TextPart(text), *images))

    @staticmethod
    def assistant_text(text: str) -> Message:
        return Message(role="assistant", parts=(TextPart(text),))

    @staticmethod
    def tool_result(call_id: str, content: str, is_error: bool = False) -> Message:
        return Message(role="tool", parts=(ToolResultPart(call_id, content, is_error),))

    @staticmethod
    def internal(text: str) -> Message:
        return Message(role="user", parts=(TextPart(text),), hidden=True)

    def text(self) -> str:
        """Concatenated text of all TextParts (diagnostics and cheap consumers)."""
        return "".join(p.text for p in self.parts if isinstance(p, TextPart))
