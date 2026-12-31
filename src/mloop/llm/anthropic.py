"""Anthropic Messages wire adapter (pure functions, TASK-3).

Key shape differences from OpenAI: system is a top-level payload field,
tool results fold into a single user message, max_tokens is required,
thinking blocks replay with their signature.
"""

from __future__ import annotations

from typing import Any

from mloop.errors import ModelCallError
from mloop.llm.types import LLMRequest, LLMResponse, StopReason
from mloop.messages import (
    ContentPart,
    ImagePart,
    Message,
    TextPart,
    ToolCallPart,
    ToolResultPart,
)
from mloop.protocols import visible_messages
from mloop.types import TokenUsage, ToolSpec

_STOP_TO_REASON = {
    "end_turn": StopReason.END_TURN,
    "tool_use": StopReason.TOOL_USE,
    "max_tokens": StopReason.MAX_TOKENS,
    "stop_sequence": StopReason.STOP_SEQUENCE,
}

DEFAULT_MAX_TOKENS = 4096


def _image_to_block(image: ImagePart) -> dict:
    if image.url is not None and not image.url.startswith("data:"):
        source: dict = {"type": "url", "url": image.url}
    elif image.url is not None:
        # data URL -> base64 source
        header, _, data = image.url.partition(",")
        media = header.removeprefix("data:").removesuffix(";base64") or image.media_type
        source = {"type": "base64", "media_type": media, "data": data}
    else:
        assert image.data is not None
        source = {"type": "base64", "media_type": image.media_type, "data": image.data}
    return {"type": "image", "source": source}


def _validate_tool_ids(messages: list[Message]) -> None:
    call_ids: list[str] = []
    result_ids: list[str] = []
    for message in messages:
        for part in message.parts:
            if isinstance(part, ToolCallPart):
                call_ids.append(part.id)
            elif isinstance(part, ToolResultPart):
                result_ids.append(part.call_id)
    for kind, ids in (("tool_use", call_ids), ("tool_result", result_ids)):
        seen: set[str] = set()
        for id_ in ids:
            if id_ in seen:
                raise ModelCallError(f"duplicate {kind} id before send: {id_}")
            seen.add(id_)


def _assistant_content(message: Message) -> list[dict]:
    blocks: list[dict] = []
    # Replay thinking blocks (with signature) first, per Anthropic tool-use rules.
    replay = message.metadata.get("reasoning_blocks") or []
    blocks.extend(replay)
    text = "".join(p.text for p in message.parts if isinstance(p, TextPart))
    if text:
        blocks.append({"type": "text", "text": text})
    for part in message.parts:
        if isinstance(part, ToolCallPart):
            blocks.append(
                {"type": "tool_use", "id": part.id, "name": part.name, "input": part.arguments}
            )
    if not blocks:
        raise ModelCallError("assistant message has no content blocks")
    return blocks


def _user_content(message: Message) -> str | list[dict]:
    text = "".join(p.text for p in message.parts if isinstance(p, TextPart))
    images = [p for p in message.parts if isinstance(p, ImagePart)]
    if not images:
        return text
    blocks: list[dict] = [{"type": "text", "text": text}]
    blocks.extend(_image_to_block(image) for image in images)
    return blocks


def _messages_to_wire(messages: list[Message]) -> list[dict]:
    """Fold consecutive tool-role messages into one user message of tool_result blocks."""
    entries: list[dict] = []
    pending_results: list[dict] = []

    def flush_results() -> None:
        if pending_results:
            entries.append({"role": "user", "content": list(pending_results)})
            pending_results.clear()

    for message in messages:
        if message.role == "tool":
            for part in message.parts:
                if isinstance(part, ToolResultPart):
                    block: dict = {
                        "type": "tool_result",
                        "tool_use_id": part.call_id,
                        "content": part.content,
                    }
                    if part.is_error:
                        block["is_error"] = True
                    pending_results.append(block)
            continue
        flush_results()
        if message.role == "assistant":
            entries.append({"role": "assistant", "content": _assistant_content(message)})
        else:
            entries.append({"role": message.role, "content": _user_content(message)})
    flush_results()
    return entries


def _tool_to_wire(tool: ToolSpec) -> dict:
    return {"name": tool.name, "description": tool.description, "input_schema": tool.parameters}


def _apply_cache(payload: dict, request: LLMRequest) -> None:
    cache = request.cache
    if cache is None:
        return
    control: dict = {"type": "ephemeral"}
    if cache.ttl:
        control["ttl"] = cache.ttl
    if cache.cache_system and isinstance(payload.get("system"), str):
        payload["system"] = [{"type": "text", "text": payload["system"], "cache_control": control}]
    index = cache.message_index
    if index is not None and 0 <= index < len(payload["messages"]):
        content = payload["messages"][index]["content"]
        if isinstance(content, list) and content:
            content[-1]["cache_control"] = dict(control)
        elif isinstance(content, str):
            payload["messages"][index]["content"] = [
                {"type": "text", "text": content, "cache_control": dict(control)}
            ]


def request_to_wire(request: LLMRequest) -> dict:
    """Neutral request -> Anthropic Messages payload."""
    visible = visible_messages(request.messages)
    _validate_tool_ids(visible)
    payload: dict[str, Any] = {
        "model": request.model,
        "max_tokens": request.max_tokens if request.max_tokens is not None else DEFAULT_MAX_TOKENS,
        "messages": _messages_to_wire(visible),
    }
    if request.system is not None:
        payload["system"] = request.system
    if request.tools:
        payload["tools"] = [_tool_to_wire(t) for t in request.tools]
    if request.temperature is not None:
        payload["temperature"] = request.temperature
    payload.update(request.extra)
    _apply_cache(payload, request)
    return payload


def _parts_from_content(content: list) -> tuple[ContentPart, ...]:
    parts: list[ContentPart] = []
    for block in content:
        kind = block.get("type")
        if kind == "text":
            parts.append(TextPart(block.get("text", "")))
        elif kind == "tool_use":
            parts.append(
                ToolCallPart(id=block.get("id", ""), name=block.get("name", ""), arguments=block.get("input") or {})
            )
    return tuple(parts)


def _split_thinking(content: list) -> tuple[str | None, list[dict]]:
    reasoning: str | None = None
    blocks: list[dict] = []
    for block in content:
        if block.get("type") == "thinking":
            reasoning = block.get("thinking", "")
            blocks.append(block)
        elif block.get("type") == "redacted_thinking":
            blocks.append(block)
    return reasoning, blocks


def response_from_wire(payload: dict) -> LLMResponse:
    """Anthropic Messages payload -> neutral response."""
    content = payload.get("content") or []
    raw_stop = payload.get("stop_reason")
    stop: str | None = raw_stop if isinstance(raw_stop, str) else None
    usage = payload.get("usage") or {}
    reasoning, thinking_blocks = _split_thinking(content)
    return LLMResponse(
        parts=_parts_from_content(content),
        stop_reason=_STOP_TO_REASON.get(stop or "", StopReason.ERROR),
        usage=TokenUsage(
            input_tokens=int(usage.get("input_tokens", 0)),
            output_tokens=int(usage.get("output_tokens", 0)),
        ),
        raw=payload,
        reasoning=reasoning,
        reasoning_blocks=thinking_blocks,
    )
