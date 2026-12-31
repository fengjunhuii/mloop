"""Offline FakeModelClient (TASK-4 fixture; reused by loop tests and end-to-end).

Scripted responses, zero network. Its scores/outputs mean nothing about a real
model - it only verifies kernel plumbing.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass, field

from mloop.llm.types import (
    LLMRequest,
    LLMResponse,
    LLMStreamEvent,
    MessageDone,
    StopReason,
    TextDelta,
)
from mloop.messages import TextPart
from mloop.types import TokenUsage


@dataclass
class FakeModelClient:
    """Queue-driven model client; records every request it saw."""

    responses: list[LLMResponse] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.requests: list[LLMRequest] = []

    def complete(self, request: LLMRequest) -> LLMResponse:
        self.requests.append(request)
        if not self.responses:
            raise AssertionError("FakeModelClient ran out of scripted responses")
        return self.responses.pop(0)

    def stream(self, request: LLMRequest) -> Iterator[LLMStreamEvent]:
        response = self.complete(request)
        for part in response.parts:
            if isinstance(part, TextPart):
                yield TextDelta(part.text)
        yield MessageDone(response)


def text_response(text: str, stop: StopReason = StopReason.END_TURN) -> LLMResponse:
    return LLMResponse(
        parts=(TextPart(text),),
        stop_reason=stop,
        usage=TokenUsage(input_tokens=1, output_tokens=1),
    )
