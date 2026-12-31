"""TASK-3 B1-B6: Anthropic wire adapter behaviors."""

import pytest

from mloop.errors import ModelCallError
from mloop.llm.anthropic import DEFAULT_MAX_TOKENS, request_to_wire, response_from_wire
from mloop.llm.types import LLMRequest, PromptCacheSpec, StopReason
from mloop.messages import ImagePart, Message, TextPart, ToolCallPart
from mloop.types import TokenUsage, ToolSpec


def _simple_request(**overrides) -> LLMRequest:
    base = {"model": "claude-test", "messages": [Message.user("hi")]}
    base.update(overrides)
    return LLMRequest(**base)


def test_b1_system_is_top_level() -> None:
    payload = request_to_wire(_simple_request(system="be brief"))
    assert payload["system"] == "be brief"
    assert all(m["role"] != "system" for m in payload["messages"])


def test_b2_consecutive_tool_results_fold_into_one_user_message() -> None:
    request = _simple_request(
        messages=[
            Message.user("run two"),
            Message.assistant_text("ok"),
            Message.tool_result("c1", "out1"),
            Message.tool_result("c2", "out2", is_error=True),
        ]
    )
    payload = request_to_wire(request)
    folded = payload["messages"][-1]
    assert folded["role"] == "user"
    assert [b["type"] for b in folded["content"]] == ["tool_result", "tool_result"]
    assert folded["content"][0]["tool_use_id"] == "c1"
    assert folded["content"][1]["is_error"] is True


def test_b3_duplicate_tool_use_id_rejected() -> None:
    request = _simple_request(
        messages=[
            Message(
                role="assistant",
                parts=(ToolCallPart(id="c1", name="a", arguments={}), ToolCallPart(id="c1", name="b", arguments={})),
            )
        ]
    )
    with pytest.raises(ModelCallError, match="duplicate tool_use id"):
        request_to_wire(request)


def test_b3_duplicate_tool_result_id_rejected() -> None:
    request = _simple_request(
        messages=[Message.tool_result("c1", "x"), Message.tool_result("c1", "y")]
    )
    with pytest.raises(ModelCallError, match="duplicate tool_result id"):
        request_to_wire(request)


def test_b4_max_tokens_defaults_to_4096() -> None:
    assert request_to_wire(_simple_request())["max_tokens"] == DEFAULT_MAX_TOKENS == 4096
    assert request_to_wire(_simple_request(max_tokens=77))["max_tokens"] == 77


def test_b5_thinking_blocks_captured_with_signature() -> None:
    payload = {
        "content": [
            {"type": "thinking", "thinking": "step one", "signature": "sig=="},
            {"type": "text", "text": "answer"},
        ],
        "stop_reason": "end_turn",
        "usage": {"input_tokens": 3, "output_tokens": 4},
    }
    response = response_from_wire(payload)
    assert response.reasoning == "step one"
    assert response.reasoning_blocks[0]["signature"] == "sig=="
    assert response.parts[0] == TextPart("answer")
    assert response.usage == TokenUsage(input_tokens=3, output_tokens=4)


def test_b5_redacted_thinking_kept_in_blocks() -> None:
    payload = {
        "content": [{"type": "redacted_thinking", "data": "xyz"}],
        "stop_reason": "end_turn",
        "usage": {},
    }
    response = response_from_wire(payload)
    assert response.reasoning is None
    assert response.reasoning_blocks == [{"type": "redacted_thinking", "data": "xyz"}]


def test_b5_signature_replayed_first_in_assistant_content() -> None:
    replay = [{"type": "thinking", "thinking": "s", "signature": "sig=="}]
    request = _simple_request(
        messages=[
            Message(
                role="assistant",
                metadata={"reasoning_blocks": replay},
                parts=(TextPart("doing"), ToolCallPart(id="c1", name="t", arguments={"a": 1})),
            )
        ]
    )
    payload = request_to_wire(request)
    blocks = payload["messages"][-1]["content"]
    assert blocks[0] == replay[0]
    assert [b["type"] for b in blocks] == ["thinking", "text", "tool_use"]
    assert blocks[2]["input"] == {"a": 1}


def test_b6_cache_control_on_system_and_message() -> None:
    request = _simple_request(
        system="sys",
        cache=PromptCacheSpec(cache_system=True, message_index=0, ttl="1h"),
    )
    payload = request_to_wire(request)
    assert payload["system"][0]["cache_control"] == {"type": "ephemeral", "ttl": "1h"}
    assert payload["messages"][0]["content"][0]["cache_control"]["type"] == "ephemeral"


def test_tools_use_input_schema() -> None:
    tool = ToolSpec(name="t", description="d", parameters={"type": "object"})
    payload = request_to_wire(_simple_request(tools=[tool]))
    assert payload["tools"] == [{"name": "t", "description": "d", "input_schema": {"type": "object"}}]


def test_stop_reason_mapping() -> None:
    def payload_with(stop: str) -> dict:
        return {"content": [{"type": "text", "text": "x"}], "stop_reason": stop, "usage": {}}

    assert response_from_wire(payload_with("end_turn")).stop_reason is StopReason.END_TURN
    assert response_from_wire(payload_with("tool_use")).stop_reason is StopReason.TOOL_USE
    assert response_from_wire(payload_with("max_tokens")).stop_reason is StopReason.MAX_TOKENS
    assert response_from_wire(payload_with("stop_sequence")).stop_reason is StopReason.STOP_SEQUENCE
    assert response_from_wire(payload_with("other")).stop_reason is StopReason.ERROR


def test_images_use_anthropic_source_shapes() -> None:
    by_url = Message.user_with_images("look", [ImagePart(url="https://x/cat.png")])
    by_data = Message.user_with_images("look", [ImagePart(data="QUJD", media_type="image/jpeg")])
    blocks = request_to_wire(_simple_request(messages=[by_url]))["messages"][-1]["content"]
    assert blocks[1]["source"] == {"type": "url", "url": "https://x/cat.png"}
    blocks = request_to_wire(_simple_request(messages=[by_data]))["messages"][-1]["content"]
    assert blocks[1]["source"] == {"type": "base64", "media_type": "image/jpeg", "data": "QUJD"}


def test_hidden_excluded_and_assistant_empty_raises() -> None:
    request = _simple_request(messages=[Message.internal("x"), Message.assistant_text("a")])
    assert len(request_to_wire(request)["messages"]) == 1
    with pytest.raises(ModelCallError, match="no content blocks"):
        request_to_wire(_simple_request(messages=[Message(role="assistant", parts=())]))
