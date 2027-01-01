"""Threshold compaction: keep head + tail, summarize the middle (TASK-7, ITEM-15).

The tail window never starts on a tool result (tool-pair safety); orphan tool
results whose calls were summarized away are removed afterwards. The middle is
summarized through the ModelClient port (one extra call, tools=[]).
"""

from __future__ import annotations

from dataclasses import dataclass

from mloop.llm.types import LLMRequest
from mloop.messages import Message, TextPart, ToolCallPart, ToolResultPart
from mloop.protocols import ModelClient

SUMMARY_PREFIX = "[compacted context summary]"


@dataclass
class CompactResult:
    messages: list[Message]
    summary_text: str | None = None
    compacted_count: int = 0


def _starts_on_tool_result(messages: list[Message]) -> bool:
    if not messages:
        return False
    first = messages[0]
    if first.role == "tool":
        return True
    return any(isinstance(part, ToolResultPart) for part in first.parts)


def drop_orphan_tool_results(messages: list[Message]) -> list[Message]:
    """Remove tool results whose tool calls are gone, and dangling calls too."""
    call_ids = {
        part.id
        for message in messages
        for part in message.parts
        if isinstance(part, ToolCallPart)
    }
    result_ids = {
        part.call_id
        for message in messages
        for part in message.parts
        if isinstance(part, ToolResultPart)
    }
    kept: list[Message] = []
    for message in messages:
        if message.role == "tool":
            results = [p for p in message.parts if isinstance(p, ToolResultPart) and p.call_id in call_ids]
            if not results:
                continue  # orphan tool result: its call was compacted away
            kept.append(Message(role="tool", parts=tuple(results), metadata=message.metadata))
            continue
        if message.role == "assistant":
            parts = tuple(
                p
                for p in message.parts
                if not isinstance(p, ToolCallPart) or p.id in result_ids
            )
            if not parts:
                continue
            kept.append(
                Message(role="assistant", parts=parts, metadata=message.metadata, hidden=message.hidden)
            )
            continue
        kept.append(message)
    return kept


class Compactor:
    """Head + summary + tail compaction driven by the threshold check."""

    def __init__(
        self,
        model: ModelClient,
        *,
        model_name: str = "mloop",
        keep_head: int = 2,
        keep_tail: int = 6,
        summary_max_tokens: int = 512,
    ) -> None:
        self._model = model
        self._model_name = model_name
        self._keep_head = keep_head
        self._keep_tail = keep_tail
        self._summary_max_tokens = summary_max_tokens

    def _summarize(self, middle: list[Message]) -> str:
        # AC-M4-8 B1: tool results in the middle would otherwise vanish with
        # their calls (message.text() is empty for tool rows) - keep one
        # placeholder line each so the summary transcript shows they happened.
        call_names = {
            part.id: part.name
            for message in middle
            for part in message.parts
            if isinstance(part, ToolCallPart)
        }
        lines: list[str] = []
        for message in middle:
            for part in message.parts:
                if isinstance(part, ToolResultPart):
                    label = call_names.get(part.call_id, part.call_id)
                    lines.append(f"[tool result omitted: {label}]")
            if message.text().strip():
                lines.append(f"{message.role}: {message.text()}")
        transcript = "\n".join(lines)
        request = LLMRequest(
            model=self._model_name,
            messages=[
                Message.user(
                    "Summarize the following conversation segment, preserving decisions, "
                    "results and open questions. Be terse.\n\n" + transcript
                )
            ],
            tools=[],
            max_tokens=self._summary_max_tokens,
        )
        response = self._model.complete(request)
        return "".join(p.text for p in response.parts if isinstance(p, TextPart))

    def _tail_window(self, messages: list[Message]) -> list[Message]:
        tail = messages[-self._keep_tail :] if self._keep_tail else []
        # tool-pair safety: walk the start back until it does not sit on a tool result
        start = len(messages) - len(tail)
        while start > 0 and _starts_on_tool_result(messages[start:]):
            start -= 1
        return messages[start:]

    def compact(self, messages: list[Message]) -> CompactResult:
        # clean orphans first so window computation never walks back over dead results
        messages = drop_orphan_tool_results(list(messages))
        if len(messages) <= self._keep_head + self._keep_tail:
            return CompactResult(messages=list(messages))
        head = messages[: self._keep_head]
        tail = self._tail_window(messages)
        middle = messages[self._keep_head : len(messages) - len(tail)]
        if not middle:
            return CompactResult(messages=list(messages))
        summary_text = self._summarize(middle)
        summary_message = Message.user(f"{SUMMARY_PREFIX}\n{summary_text}")
        compacted = [*head, summary_message, *tail]
        return CompactResult(
            messages=drop_orphan_tool_results(compacted),
            summary_text=summary_text,
            compacted_count=len(middle),
        )
