"""OpenAI Chat Completions wire adapter (pure functions, TASK-2).

Neutral -> wire (request_to_wire) and wire -> neutral (response_from_wire).
Provider shapes never escape this module.
"""

from __future__ import annotations

import json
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

_FINISH_TO_STOP = {
    "stop": StopReason.END_TURN,
    "tool_calls": StopReason.TOOL_USE,
    "length": StopReason.MAX_TOKENS,
    "content_filter": StopReason.CONTENT_FILTER,
}


def _image_to_block(image: ImagePart) -> dict:
    if image.url is not None:
        url = image.url
    else:
        assert image.data is not None  # ImagePart guarantees exactly one source
        url = f"data:{image.media_type};base64,{image.data}"
    return {"type": "image_url", "image_url": {"url": url}}


def _user_content(message: Message) -> str | list[dict]:
    text = "".join(p.text for p in message.parts if isinstance(p, TextPart))
    images = [p for p in message.parts if isinstance(p, ImagePart)]
    if not images:
        return text
    blocks: list[dict] = [{"type": "text", "text": text}]
    blocks.extend(_image_to_block(image) for image in images)
    return blocks


def _tool_result_content(message: Message) -> str:
    parts = [p for p in message.parts if isinstance(p, ToolResultPart)]
    if not parts:
        raise ModelCallError("tool message without ToolResultPart")
    return "\n".join(p.content for p in parts)


def _message_to_wire(message: Message) -> dict:
    if message.role == "tool":
        return {
            "role": "tool",
            "tool_call_id": message.parts[0].call_id if isinstance(message.parts[0], ToolResultPart) else "",
            "content": _tool_result_content(message),
        }
    if message.role == "assistant":
        calls = [p for p in message.parts if isinstance(p, ToolCallPart)]
        text = "".join(p.text for p in message.parts if isinstance(p, TextPart))
        entry: dict[str, Any] = {"role": "assistant", "content": text or None}
        if calls:
            entry["tool_calls"] = [
                {
                    "id": call.id,
                    "type": "function",
                    "function": {
                        "name": call.name,
                        "arguments": call.raw_arguments
                        if call.raw_arguments is not None
                        else json.dumps(call.arguments, ensure_ascii=False),
                    },
                }
                for call in calls
            ]
        return entry
    content: str | list[dict] = _user_content(message) if message.role == "user" else message.text()
    return {"role": message.role, "content": content}


def _tool_to_wire(tool: ToolSpec) -> dict:
    return {
        "type": "function",
        "function": {
            "name": tool.name,
            "description": tool.description,
            "parameters": tool.parameters,
        },
    }


def request_to_wire(request: LLMRequest) -> dict:
    """Neutral request -> OpenAI Chat Completions payload."""
    payload: dict[str, Any] = {
        "model": request.model,
        "messages": [],
    }
    if request.system is not None:
        payload["messages"].append({"role": "system", "content": request.system})
    for message in visible_messages(request.messages):
        payload["messages"].append(_message_to_wire(message))
    if request.tools:
        payload["tools"] = [_tool_to_wire(t) for t in request.tools]
    if request.temperature is not None:
        payload["temperature"] = request.temperature
    if request.max_tokens is not None:
        payload["max_tokens"] = request.max_tokens
    payload.update(request.extra)
    return payload


def _parts_from_message(message: dict) -> tuple[ContentPart, ...]:
    parts: list[ContentPart] = []
    content = message.get("content")
    if isinstance(content, str) and content:
        parts.append(TextPart(content))
    elif isinstance(content, list):
        for block in content:
            if block.get("type") == "text":
                parts.append(TextPart(block.get("text", "")))
    for call in message.get("tool_calls") or []:
        function = call.get("function", {})
        raw = function.get("arguments")
        raw_text = raw if isinstance(raw, str) else json.dumps(raw or {}, ensure_ascii=False)
        try:
            arguments = json.loads(raw_text) if raw_text else {}
        except json.JSONDecodeError as error:
            raise ModelCallError(f"invalid tool_call arguments JSON: {error}") from error
        parts.append(ToolCallPart(id=call.get("id", ""), name=function.get("name", ""), arguments=arguments, raw_arguments=raw_text))
    return tuple(parts)


def response_from_wire(payload: dict) -> LLMResponse:
    """OpenAI Chat Completions payload -> neutral response."""
    choices = payload.get("choices") or []
    if not choices:
        raise ModelCallError("response has no choices")
    message = choices[0].get("message") or {}
    stop_reason = _FINISH_TO_STOP.get(choices[0].get("finish_reason"), StopReason.ERROR)
    usage = payload.get("usage") or {}
    reasoning = message.get("reasoning_content")
    return LLMResponse(
        parts=_parts_from_message(message),
        stop_reason=stop_reason,
        usage=TokenUsage(
            input_tokens=int(usage.get("prompt_tokens", 0)),
            output_tokens=int(usage.get("completion_tokens", 0)),
        ),
        raw=payload,
        reasoning=reasoning,
    )
