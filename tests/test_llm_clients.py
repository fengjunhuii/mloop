"""TASK-4B B2-B4: ConfiguredHTTPClient offline tests (monkeypatched urlopen)."""

import io
import json
import urllib.error
import urllib.request

import pytest

from mloop.errors import ModelCallError
from mloop.llm.clients import ConfiguredHTTPClient
from mloop.llm.config import LLMConfig
from mloop.llm.types import LLMRequest, MessageDone, StopReason, TextDelta, ToolCallDelta
from mloop.messages import Message, TextPart, ToolCallPart

KEY = "sk-offline-test-key"


class FakeJSONResponse(io.BytesIO):
    """urlopen stand-in returning one JSON body; records the timeout it got."""


class RecordingFake:
    def __init__(self, respond: object, error: Exception | None = None) -> None:
        self.calls: list[dict] = []
        self.respond = respond
        self.error = error

    def __call__(self, request: urllib.request.Request, timeout: float | None = None) -> object:
        self.calls.append(
            {
                "url": request.full_url,
                "data": json.loads(request.data.decode("utf-8")),
                "headers": {k.lower(): v for k, v in request.header_items()},
                "timeout": timeout,
                "method": request.get_method(),
            }
        )
        if self.error is not None:
            raise self.error
        assert isinstance(self.respond, io.BytesIO)
        return self.respond


@pytest.fixture()
def openai_config() -> LLMConfig:
    return LLMConfig(
        api="openai-chat-completions",
        model="gpt-5",
        api_key=KEY,
        base_url="https://api.example.com/v1",
        timeout_seconds=123.0,
    )


@pytest.fixture()
def anthropic_config() -> LLMConfig:
    return LLMConfig(
        api="anthropic-messages",
        model="claude-sonnet-5-5",
        api_key=KEY,
        base_url="https://api.example.com",
        timeout_seconds=123.0,
    )


def _completion_payload(text: str) -> bytes:
    return json.dumps(
        {
            "choices": [{"message": {"content": text}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 7, "completion_tokens": 3},
        }
    ).encode("utf-8")


def test_complete_openai_request_shape(openai_config: LLMConfig) -> None:
    fake = RecordingFake(FakeJSONResponse(_completion_payload("hi")))
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(urllib.request, "urlopen", fake)
        response = ConfiguredHTTPClient(openai_config).complete(
            LLMRequest(model="gpt-5", messages=[Message.user("hello")], max_tokens=99)
        )
    call = fake.calls[0]
    assert call["url"] == "https://api.example.com/v1/chat/completions"
    assert call["method"] == "POST"
    assert call["timeout"] == 123.0
    assert call["headers"]["authorization"] == f"Bearer {KEY}"
    assert call["data"]["model"] == "gpt-5"
    assert call["data"]["max_tokens"] == 99
    assert call["data"]["messages"][0] == {"role": "user", "content": "hello"}
    assert response.parts[0] == TextPart("hi")
    assert response.usage.input_tokens == 7


def test_complete_anthropic_request_shape(anthropic_config: LLMConfig) -> None:
    body = json.dumps(
        {
            "content": [{"type": "text", "text": "bonjour"}],
            "stop_reason": "end_turn",
            "usage": {"input_tokens": 5, "output_tokens": 2},
        }
    ).encode("utf-8")
    fake = RecordingFake(FakeJSONResponse(body))
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(urllib.request, "urlopen", fake)
        client = ConfiguredHTTPClient(anthropic_config)
        response = client.complete(LLMRequest(model="claude-sonnet-5-5", messages=[Message.user("salut")]))
    call = fake.calls[0]
    assert call["url"] == "https://api.example.com/v1/messages"
    assert call["headers"]["x-api-key"] == KEY
    assert call["headers"]["anthropic-version"] == "2023-06-01"
    assert call["data"]["max_tokens"] == 4096  # Anthropic requires max_tokens
    assert response.parts[0] == TextPart("bonjour")


def test_http_error_maps_to_model_call_error_without_key(openai_config: LLMConfig) -> None:
    fake = RecordingFake(None, error=urllib.error.HTTPError("https://api.example.com/v1/chat/completions", 502, "bad gateway", None, None))
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(urllib.request, "urlopen", fake)
        with pytest.raises(ModelCallError) as excinfo:
            ConfiguredHTTPClient(openai_config).complete(LLMRequest(model="gpt-5", messages=[Message.user("x")]))
    assert "502" in str(excinfo.value)
    assert KEY not in str(excinfo.value)


def test_timeout_error_maps_to_model_call_error(openai_config: LLMConfig) -> None:
    fake = RecordingFake(None, error=TimeoutError())
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(urllib.request, "urlopen", fake)
        with pytest.raises(ModelCallError):
            ConfiguredHTTPClient(openai_config).complete(LLMRequest(model="gpt-5", messages=[Message.user("x")]))


def test_repr_never_carries_key(openai_config: LLMConfig) -> None:
    client = ConfiguredHTTPClient(openai_config)
    assert KEY not in repr(client)
    assert KEY not in str(client)


def _sse(lines: list[str]) -> FakeJSONResponse:
    return FakeJSONResponse("".join(line + "\n" for line in lines).encode("utf-8"))


def test_stream_openai_text_and_usage(openai_config: LLMConfig) -> None:
    fake = RecordingFake(
        _sse(
            [
                'data: {"choices":[{"delta":{"content":"Hel"}}]}',
                'data: {"choices":[{"delta":{"content":"lo"}}]}',
                'data: {"choices":[{"delta":{},"finish_reason":"stop"}],"usage":{"prompt_tokens":9,"completion_tokens":4}}',
                "data: [DONE]",
            ]
        )
    )
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(urllib.request, "urlopen", fake)
        events = list(ConfiguredHTTPClient(openai_config).stream(LLMRequest(model="gpt-5", messages=[Message.user("hi")], stream=True)))
    deltas = [e for e in events if isinstance(e, TextDelta)]
    done = events[-1]
    assert [d.text for d in deltas] == ["Hel", "lo"]
    assert isinstance(done, MessageDone)
    assert done.response.parts[0] == TextPart("Hello")
    assert done.response.usage == type(done.response.usage)(input_tokens=9, output_tokens=4)
    assert done.response.stop_reason == StopReason.END_TURN


def test_stream_openai_tool_call_fragments_assemble(openai_config: LLMConfig) -> None:
    fake = RecordingFake(
        _sse(
            [
                'data: {"choices":[{"delta":{"tool_calls":[{"index":0,"id":"c1","function":{"name":"get","arguments":"{\\"x\\":"}}]}}]}',
                'data: {"choices":[{"delta":{"tool_calls":[{"index":0,"function":{"arguments":"\\"1\\"}"}}]}}]}',
                'data: {"choices":[{"delta":{},"finish_reason":"tool_calls"}]}',
                "data: [DONE]",
            ]
        )
    )
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(urllib.request, "urlopen", fake)
        events = list(ConfiguredHTTPClient(openai_config).stream(LLMRequest(model="gpt-5", messages=[Message.user("hi")], stream=True)))
    fragments = [e for e in events if isinstance(e, ToolCallDelta)]
    assert len(fragments) == 2
    done = events[-1]
    assert isinstance(done, MessageDone)
    call = done.response.parts[0]
    assert isinstance(call, ToolCallPart)
    assert call.arguments == {"x": "1"}
    assert call.id == "c1"
    assert done.response.stop_reason == StopReason.TOOL_USE


def test_stream_anthropic_message_stop_terminates(anthropic_config: LLMConfig) -> None:
    fake = RecordingFake(
        _sse(
            [
                'data: {"type":"message_start"}',
                'data: {"type":"content_block_start","index":0,"content_block":{"type":"tool_use","id":"tu_1","name":"get"}}',
                'data: {"type":"content_block_delta","index":0,"delta":{"type":"input_json_delta","partial_json":"{\\"a\\":"}}',
                'data: {"type":"content_block_delta","index":0,"delta":{"type":"input_json_delta","partial_json":"2}"}}',
                'data: {"type":"message_delta","delta":{"stop_reason":"tool_use"},"usage":{"output_tokens":11}}',
                'data: {"type":"message_stop"}',
                'data: {"type":"should_never_be_reached"}',
            ]
        )
    )
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(urllib.request, "urlopen", fake)
        events = list(ConfiguredHTTPClient(anthropic_config).stream(LLMRequest(model="claude-sonnet-5-5", messages=[Message.user("hi")], stream=True)))
    done = events[-1]
    assert isinstance(done, MessageDone)
    call = done.response.parts[0]
    assert isinstance(call, ToolCallPart)
    assert call.arguments == {"a": 2}
    assert done.response.stop_reason == StopReason.TOOL_USE
    assert done.response.usage.output_tokens == 11


def test_stream_anthropic_text_delta(anthropic_config: LLMConfig) -> None:
    fake = RecordingFake(
        _sse(
            [
                'data: {"type":"content_block_delta","index":0,"delta":{"type":"text_delta","text":"你好"}}',
                'data: {"type":"message_delta","delta":{"stop_reason":"end_turn"},"usage":{"output_tokens":3}}',
                'data: {"type":"message_stop"}',
            ]
        )
    )
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(urllib.request, "urlopen", fake)
        events = list(ConfiguredHTTPClient(anthropic_config).stream(LLMRequest(model="claude-sonnet-5-5", messages=[Message.user("hi")], stream=True)))
    assert [e.text for e in events if isinstance(e, TextDelta)] == ["你好"]
    assert isinstance(events[-1], MessageDone)


def test_stream_comments_and_blank_lines_skipped(openai_config: LLMConfig) -> None:
    fake = RecordingFake(
        _sse(
            [
                ": keep-alive comment",
                "",
                'data: {"choices":[{"delta":{"content":"ok"}}]}',
                'data: {"choices":[{"delta":{},"finish_reason":"stop"}]}',
                "data: [DONE]",
            ]
        )
    )
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(urllib.request, "urlopen", fake)
        events = list(ConfiguredHTTPClient(openai_config).stream(LLMRequest(model="gpt-5", messages=[Message.user("hi")], stream=True)))
    assert [e.text for e in events if isinstance(e, TextDelta)] == ["ok"]


def test_stream_anthropic_message_start_input_tokens(anthropic_config: LLMConfig) -> None:
    """AC-M4-7 B4: message_start carries the prompt tokens - they must survive
    into the final usage instead of staying 0."""
    fake = RecordingFake(
        _sse(
            [
                'data: {"type":"message_start","message":{"usage":{"input_tokens":42,"output_tokens":1}}}',
                'data: {"type":"content_block_delta","index":0,"delta":{"type":"text_delta","text":"hi"}}',
                'data: {"type":"message_delta","delta":{"stop_reason":"end_turn"},"usage":{"output_tokens":9}}',
                'data: {"type":"message_stop"}',
            ]
        )
    )
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(urllib.request, "urlopen", fake)
        events = list(ConfiguredHTTPClient(anthropic_config).stream(LLMRequest(model="claude-sonnet-5-5", messages=[Message.user("hi")], stream=True)))
    done = events[-1]
    assert isinstance(done, MessageDone)
    assert done.response.usage.input_tokens == 42
    assert done.response.usage.output_tokens == 9
