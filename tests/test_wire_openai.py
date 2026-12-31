"""TASK-2 B1-B8: OpenAI wire adapter behaviors."""

import json

import pytest

from mloop.errors import ModelCallError
from mloop.llm.openai import request_to_wire, response_from_wire
from mloop.llm.types import LLMRequest, StopReason
from mloop.messages import ImagePart, Message, TextPart, ToolCallPart
from mloop.types import TokenUsage, ToolEffect, ToolSpec


def _simple_request(**overrides) -> LLMRequest:
    base = {"model": "gpt-test", "messages": [Message.user("hi")]}
    base.update(overrides)
    return LLMRequest(**base)


def test_b1_system_becomes_first_message() -> None:
    payload = request_to_wire(_simple_request(system="be brief"))
    assert payload["messages"][0] == {"role": "system", "content": "be brief"}
    assert payload["messages"][1] == {"role": "user", "content": "hi"}


def test_b2_tools_use_function_shape() -> None:
    tool = ToolSpec(name="read_file", description="read", parameters={"type": "object"}, effect=ToolEffect.READ_ONLY)
    payload = request_to_wire(_simple_request(tools=[tool]))
    assert payload["tools"] == [
        {"type": "function", "function": {"name": "read_file", "description": "read", "parameters": {"type": "object"}}}
    ]


def test_b3_tool_call_arguments_json_becomes_structured() -> None:
    payload = {
        "choices": [
            {
                "finish_reason": "tool_calls",
                "message": {
                    "role": "assistant",
                    "content": None,
                    "tool_calls": [
                        {"id": "c1", "type": "function", "function": {"name": "read", "arguments": '{"path": "a.txt"}'}}
                    ],
                },
            }
        ],
        "usage": {"prompt_tokens": 10, "completion_tokens": 5},
    }
    response = response_from_wire(payload)
    call = response.parts[0]
    assert isinstance(call, ToolCallPart)
    assert call.arguments == {"path": "a.txt"}
    assert call.raw_arguments == '{"path": "a.txt"}'
    assert response.stop_reason is StopReason.TOOL_USE
    assert response.usage == TokenUsage(input_tokens=10, output_tokens=5)


def test_b4_tool_result_becomes_tool_message() -> None:
    request = _simple_request(messages=[Message.user("run"), Message.tool_result("c1", "file content")])
    payload = request_to_wire(request)
    assert payload["messages"][-1] == {"role": "tool", "tool_call_id": "c1", "content": "file content"}


def test_b5_images_become_image_url_blocks() -> None:
    by_url = Message.user_with_images("look", [ImagePart(url="https://x/cat.png")])
    by_data = Message.user_with_images("look", [ImagePart(data="QUJD", media_type="image/jpeg")])
    payload = request_to_wire(_simple_request(messages=[by_url]))
    blocks = payload["messages"][-1]["content"]
    assert blocks[1] == {"type": "image_url", "image_url": {"url": "https://x/cat.png"}}
    payload = request_to_wire(_simple_request(messages=[by_data]))
    assert payload["messages"][-1]["content"][1]["image_url"]["url"] == "data:image/jpeg;base64,QUJD"


def test_b6_finish_reason_mapping() -> None:
    def payload_with(finish: str) -> dict:
        return {"choices": [{"finish_reason": finish, "message": {"role": "assistant", "content": "x"}}], "usage": {}}

    assert response_from_wire(payload_with("stop")).stop_reason is StopReason.END_TURN
    assert response_from_wire(payload_with("tool_calls")).stop_reason is StopReason.TOOL_USE
    assert response_from_wire(payload_with("length")).stop_reason is StopReason.MAX_TOKENS
    assert response_from_wire(payload_with("content_filter")).stop_reason is StopReason.CONTENT_FILTER
    assert response_from_wire(payload_with("weird")).stop_reason is StopReason.ERROR
    assert response_from_wire({"choices": [{"message": {"role": "assistant", "content": "x"}}], "usage": {}}).stop_reason is StopReason.ERROR


def test_b7_temperature_max_tokens_and_extra_pass_through() -> None:
    payload = request_to_wire(_simple_request(temperature=0.2, max_tokens=100, extra={"user": "u1"}))
    assert payload["temperature"] == 0.2
    assert payload["max_tokens"] == 100
    assert payload["user"] == "u1"


def test_b8_reasoning_content_captured() -> None:
    payload = {
        "choices": [{"finish_reason": "stop", "message": {"role": "assistant", "content": "x", "reasoning_content": "thinking..."}}],
        "usage": {},
    }
    response = response_from_wire(payload)
    assert response.reasoning == "thinking..."


def test_assistant_message_with_text_and_tool_calls_round_shape() -> None:
    request = _simple_request(
        messages=[
            Message.user("run it"),
            Message(
                role="assistant",
                parts=(TextPart("running"), ToolCallPart(id="c9", name="exec", arguments={"cmd": "ls"})),
            ),
        ]
    )
    payload = request_to_wire(request)
    entry = payload["messages"][-1]
    assert entry["content"] == "running"
    assert entry["tool_calls"][0]["function"]["arguments"] == json.dumps({"cmd": "ls"}, ensure_ascii=False)


def test_hidden_messages_excluded() -> None:
    request = _simple_request(messages=[Message.internal("scratch"), Message.user("visible")])
    payload = request_to_wire(request)
    assert len(payload["messages"]) == 1


def test_empty_arguments_string_parses_to_empty_dict() -> None:
    payload = {
        "choices": [
            {"finish_reason": "tool_calls", "message": {"role": "assistant", "content": None, "tool_calls": [
                {"id": "c", "type": "function", "function": {"name": "n", "arguments": ""}}
            ]}},
        ],
        "usage": {},
    }
    call = response_from_wire(payload).parts[0]
    assert call.arguments == {}


def test_invalid_arguments_json_raises_model_call_error() -> None:
    payload = {
        "choices": [
            {"finish_reason": "tool_calls", "message": {"role": "assistant", "content": None, "tool_calls": [
                {"id": "c", "type": "function", "function": {"name": "n", "arguments": "{broken"}}
            ]}},
        ],
        "usage": {},
    }
    with pytest.raises(ModelCallError, match="invalid tool_call arguments"):
        response_from_wire(payload)


def test_no_choices_raises() -> None:
    with pytest.raises(ModelCallError, match="no choices"):
        response_from_wire({"choices": []})
