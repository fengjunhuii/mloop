"""Context management: CJK-aware estimation and threshold compaction (TASK-7)."""

from mloop.context.compaction import Compactor, CompactResult, drop_orphan_tool_results
from mloop.context.estimation import (
    IMAGE_TOKENS,
    estimate_message_tokens,
    estimate_messages_tokens,
    estimate_text_tokens,
    should_compact,
)

__all__ = [
    "IMAGE_TOKENS",
    "CompactResult",
    "Compactor",
    "drop_orphan_tool_results",
    "estimate_message_tokens",
    "estimate_messages_tokens",
    "estimate_text_tokens",
    "should_compact",
]
