"""TASK-4 / AC-M1-2: neutral -> wire -> neutral roundtrip semantic consistency."""

import json

from mloop.llm.anthropic import request_to_wire as anthropic_request
from mloop.llm.anthropic import response_from_wire as anthropic_response
from mloop.llm.openai import request_to_wire as openai_request
from mloop.llm.openai import response_from_wire as openai_response
from mloop.llm.types import LLMRequest
from mloop.messages import ImagePart, Message, TextPart, ToolCallPart
from mloop.types import TokenUsage, ToolSpec


def _openai_body_from_parts(parts, finish: str = "stop") -> dict:
    message: dict = {"role": "assistant"}
    texts = [p.text for p in parts if isinstance(p, TextPart)]
    if texts:
        message["content"] = "".join(texts)
    calls = [p for p in parts if isinstance(p, ToolCallPart)]
    if calls:
        message["tool_calls"] = [
            {
                "id": c.id,
                "type": "function",
                "function": {
                    "name": c.name,
                    "arguments": c.raw_arguments
                    if c.raw_arguments is not None
                    else json.dumps(c.arguments, ensure_ascii=False),
                },
            }
            for c in calls
        ]
    return {"choices": [{"finish_reason": finish, "message": message}], "usage": {"prompt_tokens": 1, "completion_tokens": 1}}


def _anthropic_body_from_parts(parts, stop: str = "end_turn") -> dict:
    content = []
    for p in parts:
        if isinstance(p, TextPart):
            content.append({"type": "text", "text": p.text})
        elif isinstance(p, ToolCallPart):
            content.append({"type": "tool_use", "id": p.id, "name": p.name, "input": p.arguments})
    return {"content": content, "stop_reason": stop, "usage": {"input_tokens": 1, "output_tokens": 1}}


def test_b1_text_roundtrip_both_providers() -> None:
    original = (TextPart("hello world"),)
    openai_back = openai_response(_openai_body_from_parts(original)).parts
    anthropic_back = anthropic_response(_anthropic_body_from_parts(original)).parts
    assert openai_back == original
    assert anthropic_back == original


def test_b1_tool_call_roundtrip_both_providers() -> None:
    original = (ToolCallPart(id="c1", name="read_file", arguments={"path": "a.txt"}),)
    openai_parts = openai_response(
        _openai_body_from_parts(original, finish="tool_calls")
    ).parts
    # raw_arguments preserves the wire bytes; structured arguments must equal.
    assert openai_parts[0].arguments == original[0].arguments
    assert openai_parts[0].id == "c1" and openai_parts[0].name == "read_file"
    anthropic_parts = anthropic_response(
        _anthropic_body_from_parts(original, stop="tool_use")
    ).parts
    assert anthropic_parts == original


def test_b1_mixed_text_plus_tool_call_roundtrip() -> None:
    original = (TextPart("doing it"), ToolCallPart(id="c2", name="exec", arguments={"cmd": "ls"}))
    openai_parts = openai_response(_openai_body_from_parts(original, finish="tool_calls")).parts
    assert openai_parts[0] == original[0]
    assert openai_parts[1].arguments == original[1].arguments
    assert anthropic_response(_anthropic_body_from_parts(original, stop="tool_use")).parts == original


def test_b2_openai_reasoning_roundtrip() -> None:
    body = _openai_body_from_parts((TextPart("x"),))
    body["choices"][0]["message"]["reasoning_content"] = "chain of thought"
    assert openai_response(body).reasoning == "chain of thought"


def test_b2_anthropic_thinking_signature_survives_replay() -> None:
    block = {"type": "thinking", "thinking": "step", "signature": "sig=="}
    response = anthropic_response(
        {"content": [block, {"type": "text", "text": "done"}], "stop_reason": "end_turn", "usage": {}}
    )
    assert response.reasoning_blocks == [block]
    # Replay through assistant metadata onto the wire: block bytes preserved.
    message = Message(role="assistant", metadata={"reasoning_blocks": response.reasoning_blocks}, parts=(TextPart("done"),))
    wire = anthropic_request(LLMRequest(model="m", messages=[message]))
    assert wire["messages"][-1]["content"][0] == block


def test_b3_same_neutral_request_to_both_wires_preserves_semantics() -> None:
    request = LLMRequest(
        model="m",
        system="be brief",
        messages=[Message.user("run it"), Message.tool_result("c1", "out")],
        tools=[ToolSpec(name="t1", description="d", parameters={"type": "object"})],
        max_tokens=128,
    )
    openai_wire = openai_request(request)
    anthropic_wire = anthropic_request(request)
    # Tool ids survive both wires.
    openai_ids = [m.get("tool_calls", [{}])[0].get("id") for m in openai_wire["messages"] if m.get("tool_calls")]
    assert openai_ids == []
    anthropic_results = [
        b["tool_use_id"]
        for m in anthropic_wire["messages"]
        for b in (m["content"] if isinstance(m["content"], list) else [])
        if isinstance(b, dict) and b.get("type") == "tool_result"
    ]
    assert anthropic_results == ["c1"]
    openai_results = [m["tool_call_id"] for m in openai_wire["messages"] if m["role"] == "tool"]
    assert openai_results == ["c1"]
    # System semantics preserved (position differs by design).
    assert openai_wire["messages"][0]["content"] == "be brief"
    assert anthropic_wire["system"] == "be brief"
    assert anthropic_wire["max_tokens"] == 128 and openai_wire["max_tokens"] == 128
    # Tool declarations carry the same name on both wires.
    assert openai_wire["tools"][0]["function"]["name"] == "t1"
    assert anthropic_wire["tools"][0]["name"] == "t1"


def test_b1_image_url_survives_openai_wire_shape() -> None:
    image = ImagePart(url="https://x/cat.png")
    wire = openai_request(LLMRequest(model="m", messages=[Message.user_with_images("look", [image])]))
    blocks = wire["messages"][-1]["content"]
    assert blocks[1] == {"type": "image_url", "image_url": {"url": "https://x/cat.png"}}


def test_usage_normalization_both_providers() -> None:
    openai_usage = openai_response(_openai_body_from_parts((TextPart("x"),))).usage
    anthropic_usage = anthropic_response(_anthropic_body_from_parts((TextPart("x"),))).usage
    assert openai_usage == anthropic_usage == TokenUsage(input_tokens=1, output_tokens=1)
