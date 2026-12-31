"""CJK-aware token estimation (TASK-7, ITEM-14).

Latin text is roughly chars/4 tokens; CJK text chars/1.5; mixed strings are
bucketed per character class; every image counts as a flat 768 tokens.
Pure functions, no model calls.
"""

from __future__ import annotations

import math

from mloop.messages import ImagePart, Message, TextPart, ToolCallPart, ToolResultPart

IMAGE_TOKENS = 768
LATIN_CHARS_PER_TOKEN = 4.0
CJK_CHARS_PER_TOKEN = 1.5

_CJK_RANGES = (
    (0x4E00, 0x9FFF),  # CJK unified ideographs
    (0x3400, 0x4DBF),  # extension A
    (0xF900, 0xFAFF),  # compatibility ideographs
    (0x3000, 0x303F),  # CJK punctuation
    (0xFF01, 0xFF60),  # fullwidth forms
)


def _is_cjk(char: str) -> bool:
    code = ord(char)
    return any(lo <= code <= hi for lo, hi in _CJK_RANGES)


def estimate_text_tokens(text: str) -> int:
    if not text:
        return 0
    cjk = sum(1 for char in text if _is_cjk(char))
    latin = len(text) - cjk
    return math.ceil(latin / LATIN_CHARS_PER_TOKEN + cjk / CJK_CHARS_PER_TOKEN)


def estimate_message_tokens(message: Message) -> int:
    total = 0
    for part in message.parts:
        if isinstance(part, ImagePart):
            total += IMAGE_TOKENS
        elif isinstance(part, ToolCallPart):
            total += estimate_text_tokens(str(part.arguments))
        elif isinstance(part, ToolResultPart):
            total += estimate_text_tokens(part.content)
        elif isinstance(part, TextPart):
            total += estimate_text_tokens(part.text)
    return total


def estimate_messages_tokens(messages: list[Message]) -> int:
    return sum(estimate_message_tokens(message) for message in messages)


def should_compact(messages: list[Message], max_tokens: int) -> bool:
    """Compaction triggers when the estimate reaches 70% of the window (spec F1.7)."""
    if max_tokens <= 0:
        return False
    return estimate_messages_tokens(messages) >= max_tokens * 0.7
