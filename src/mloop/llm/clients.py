"""ConfiguredHTTPClient: urllib transport + SSE streaming (TASK-4B, ITEM-6).

stdlib only; timeout is explicit; error messages never carry provider secrets.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from collections.abc import Iterator
from typing import Any

from mloop.errors import ModelCallError
from mloop.llm import anthropic as anthropic_wire
from mloop.llm import openai as openai_wire
from mloop.llm.config import LLMConfig
from mloop.llm.types import (
    LLMRequest,
    LLMResponse,
    LLMStreamEvent,
    MessageDone,
    StopReason,
    TextDelta,
    ToolCallDelta,
)
from mloop.messages import TextPart, ToolCallPart
from mloop.types import TokenUsage

_OPENAI_PATH = "/chat/completions"
_ANTHROPIC_PATH = "/v1/messages"

_OPENAI_FINISH = {
    "stop": StopReason.END_TURN,
    "tool_calls": StopReason.TOOL_USE,
    "length": StopReason.MAX_TOKENS,
    "content_filter": StopReason.CONTENT_FILTER,
}


class ConfiguredHTTPClient:
    """ModelClient port backed by LLMConfig; wire adapter chosen by api alias."""

    def __init__(self, config: LLMConfig) -> None:
        self.config = config
        self._wire = openai_wire if config.api == "openai-chat-completions" else anthropic_wire

    def __repr__(self) -> str:
        return (
            f"ConfiguredHTTPClient(api={self.config.api!r}, model={self.config.model!r}, "
            f"base_url={self.config.base_url!r})"
        )

    def _url(self) -> str:
        base = (self.config.base_url or "").rstrip("/")
        if not base:
            raise ModelCallError("base_url is not configured")
        suffix = _ANTHROPIC_PATH if self.config.api == "anthropic-messages" else _OPENAI_PATH
        return base + suffix

    def _headers(self) -> dict[str, str]:
        headers: dict[str, str] = {"Content-Type": "application/json"}
        headers.update(self.config.headers)
        if self.config.api == "anthropic-messages":
            headers["x-api-key"] = self.config.api_key
            headers["anthropic-version"] = "2023-06-01"
        else:
            headers["Authorization"] = f"Bearer {self.config.api_key}"
        return headers

    def _post(self, payload: dict) -> dict:
        request = urllib.request.Request(
            self._url(),
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers=self._headers(),
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=self.config.timeout_seconds) as response:
                body = response.read()
        except urllib.error.HTTPError as error:
            raise ModelCallError(f"model http status {error.code}") from error
        except (urllib.error.URLError, TimeoutError, OSError) as error:
            reason = getattr(error, "reason", None) or type(error).__name__
            raise ModelCallError(f"model request failed: {reason}") from error
        try:
            data = json.loads(body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise ModelCallError(f"model response is not valid JSON: {error}") from error
        if not isinstance(data, dict):
            raise ModelCallError("model response JSON is not an object")
        return data

    def complete(self, request: LLMRequest) -> LLMResponse:
        return self._wire.response_from_wire(self._post(self._wire.request_to_wire(request)))

    def stream(self, request: LLMRequest) -> Iterator[LLMStreamEvent]:
        payload = self._wire.request_to_wire(request)
        payload["stream"] = True
        request_obj = urllib.request.Request(
            self._url(),
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers=self._headers(),
            method="POST",
        )
        try:
            response = urllib.request.urlopen(request_obj, timeout=self.config.timeout_seconds)
        except urllib.error.HTTPError as error:
            raise ModelCallError(f"model http status {error.code}") from error
        except (urllib.error.URLError, TimeoutError, OSError) as error:
            reason = getattr(error, "reason", None) or type(error).__name__
            raise ModelCallError(f"model request failed: {reason}") from error
        with response:
            yield from self._iter_stream(response)

    def _iter_stream(self, response: Any) -> Iterator[LLMStreamEvent]:
        if self.config.api == "openai-chat-completions":
            yield from _iter_openai_stream(response)
        else:
            yield from _iter_anthropic_stream(response)


def _sse_payloads(response: Any) -> Iterator[str]:
    """Yield raw SSE data strings; strips 'data: ' framing, skips blanks/comments."""
    for raw_line in response:
        line = raw_line.decode("utf-8", errors="replace").strip() if isinstance(raw_line, bytes) else raw_line.strip()
        if not line or line.startswith(":"):
            continue
        if line.startswith("data:"):
            yield line[len("data:"):].strip()


def _finish_openai_stream(
    text: str, calls: dict[int, dict], usage: TokenUsage, stop: StopReason
) -> LLMResponse:
    parts: list[Any] = []
    if text:
        parts.append(TextPart(text))
    for index in sorted(calls):
        call = calls[index]
        raw_args = call.get("arguments", "")
        try:
            arguments = json.loads(raw_args) if raw_args else {}
        except json.JSONDecodeError as error:
            raise ModelCallError(f"invalid streamed tool arguments JSON: {error}") from error
        parts.append(ToolCallPart(id=call.get("id", ""), name=call.get("name", ""), arguments=arguments))
    return LLMResponse(
        parts=tuple(parts), stop_reason=stop, usage=usage, raw={"streamed": True}
    )


def _iter_openai_stream(response: Any) -> Iterator[LLMStreamEvent]:
    text_chunks: list[str] = []
    calls: dict[int, dict] = {}
    usage = TokenUsage()
    stop = StopReason.ERROR
    for data_line in _sse_payloads(response):
        if data_line == "[DONE]":
            break
        data = json.loads(data_line)
        if isinstance(data.get("usage"), dict):
            usage = TokenUsage(
                input_tokens=int(data["usage"].get("prompt_tokens", 0)),
                output_tokens=int(data["usage"].get("completion_tokens", 0)),
            )
        choices = data.get("choices") or []
        if not choices:
            continue
        delta = choices[0].get("delta") or {}
        content = delta.get("content")
        if content:
            text_chunks.append(content)
            yield TextDelta(content)
        for tc in delta.get("tool_calls") or []:
            index = int(tc.get("index", 0))
            slot = calls.setdefault(index, {"id": "", "name": "", "arguments": ""})
            function = tc.get("function") or {}
            if tc.get("id"):
                slot["id"] = tc["id"]
            if function.get("name"):
                slot["name"] = function["name"]
            args_delta = function.get("arguments") or ""
            if args_delta:
                slot["arguments"] += args_delta
            yield ToolCallDelta(
                index=index,
                id=tc.get("id"),
                name=function.get("name"),
                arguments_delta=args_delta,
            )
        finish = choices[0].get("finish_reason")
        if finish:
            stop = _OPENAI_FINISH.get(finish, StopReason.ERROR)
    yield MessageDone(_finish_openai_stream("".join(text_chunks), calls, usage, stop))


def _iter_anthropic_stream(response: Any) -> Iterator[LLMStreamEvent]:
    text_chunks: list[str] = []
    calls: dict[int, dict] = {}
    usage = TokenUsage()
    stop = StopReason.ERROR
    for data_line in _sse_payloads(response):
        data = json.loads(data_line)
        kind = data.get("type")
        if kind == "message_start":
            # Anthropic reports prompt tokens here, once, before any delta
            start_usage = (data.get("message") or {}).get("usage") or {}
            if start_usage.get("input_tokens") is not None:
                usage = TokenUsage(
                    input_tokens=int(start_usage["input_tokens"]),
                    output_tokens=usage.output_tokens,
                )
        elif kind == "content_block_start":
            block = data.get("content_block") or {}
            if block.get("type") == "tool_use":
                index = int(data.get("index", 0))
                calls[index] = {"id": block.get("id", ""), "name": block.get("name", ""), "arguments": ""}
                yield ToolCallDelta(index=index, id=block.get("id"), name=block.get("name"))
        elif kind == "content_block_delta":
            delta = data.get("delta") or {}
            if delta.get("type") == "text_delta" and delta.get("text"):
                text_chunks.append(delta["text"])
                yield TextDelta(delta["text"])
            elif delta.get("type") == "input_json_delta":
                index = int(data.get("index", 0))
                fragment = delta.get("partial_json") or ""
                calls.setdefault(index, {"id": "", "name": "", "arguments": ""})
                calls[index]["arguments"] += fragment
                yield ToolCallDelta(index=index, arguments_delta=fragment)
        elif kind == "message_delta":
            delta = data.get("delta") or {}
            raw_stop = delta.get("stop_reason")
            if isinstance(raw_stop, str):
                stop = anthropic_wire._STOP_TO_REASON.get(raw_stop, StopReason.ERROR)
            message_usage = data.get("usage") or {}
            if message_usage.get("output_tokens") is not None:
                usage = TokenUsage(
                    input_tokens=usage.input_tokens,
                    output_tokens=int(message_usage["output_tokens"]),
                )
        elif kind == "message_stop":
            break
    parts: list[Any] = []
    if text_chunks:
        parts.append(TextPart("".join(text_chunks)))
    for index in sorted(calls):
        call = calls[index]
        raw_args = call["arguments"]
        try:
            arguments = json.loads(raw_args) if raw_args else {}
        except json.JSONDecodeError as error:
            raise ModelCallError(f"invalid streamed tool arguments JSON: {error}") from error
        parts.append(ToolCallPart(id=call["id"], name=call["name"], arguments=arguments))
    yield MessageDone(
        LLMResponse(
            parts=tuple(parts), stop_reason=stop, usage=usage, raw={"streamed": True}
        )
    )
