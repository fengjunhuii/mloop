"""TASK-1 B2/B3/B5: neutral LLM types, protocols, errors."""

import pytest

from mloop.errors import AgentLoopInterrupted, MLoopError, ModelCallError, WaitingForUserInput
from mloop.llm.types import (
    LLMRequest,
    LLMResponse,
    MessageDone,
    PromptCacheSpec,
    StopReason,
    TextDelta,
    ToolCallDelta,
)
from mloop.messages import Message, TextPart
from mloop.protocols import (
    CacheStrategy,
    ListEventSink,
    ModelClient,
    NoopCacheStrategy,
    NoopModelClient,
    NoopToolDispatcher,
    StaticSystemPrompt,
    SystemPromptProvider,
    ToolDispatcher,
)
from mloop.types import TokenUsage, ToolEffect, ToolSpec


def test_stop_reason_six_value_set() -> None:
    assert {r.value for r in StopReason} == {
        "end_turn",
        "tool_use",
        "max_tokens",
        "stop_sequence",
        "content_filter",
        "error",
    }


def test_llm_request_defaults() -> None:
    request = LLMRequest(model="m1", messages=[Message.user("hi")])
    assert request.system is None
    assert request.tools == []
    assert request.stream is False
    assert request.cache is None


def test_llm_response_holds_parts_and_usage() -> None:
    response = LLMResponse(
        parts=(TextPart("ok"),),
        stop_reason=StopReason.END_TURN,
        usage=TokenUsage(input_tokens=3, output_tokens=2),
    )
    assert response.usage.add(TokenUsage(1, 1)) == TokenUsage(4, 3)
    assert response.stop_reason is StopReason.END_TURN


def test_stream_event_variants() -> None:
    assert TextDelta("x").text == "x"
    delta = ToolCallDelta(index=0, id="t1", name="run", arguments_delta="{")
    assert delta.arguments_delta == "{"
    done = MessageDone(
        response=LLMResponse(parts=(), stop_reason=StopReason.END_TURN, usage=TokenUsage())
    )
    assert done.response.stop_reason == StopReason.END_TURN


def test_cache_spec_fields() -> None:
    spec = PromptCacheSpec(cache_tools=True, cache_system=True, message_index=2, ttl="5m")
    assert spec.ttl == "5m"


def test_protocols_runtime_checkable_and_noops_instantiate() -> None:
    assert issubclass(NoopModelClient, ModelClient)
    assert issubclass(NoopToolDispatcher, ToolDispatcher)
    assert issubclass(StaticSystemPrompt, SystemPromptProvider)
    assert issubclass(NoopCacheStrategy, CacheStrategy)
    noop_client = NoopModelClient()
    request = LLMRequest(model="m", messages=[])
    with pytest.raises(ModelCallError):
        noop_client.complete(request)
    dispatcher = NoopToolDispatcher()
    assert dispatcher.specs() == ()
    assert dispatcher.dispatch("x", {})["ok"] is False
    assert StaticSystemPrompt("p").build() == "p"
    assert NoopCacheStrategy().prepare(request) is request


def test_tool_spec_effect_default_and_enum() -> None:
    spec = ToolSpec(name="t")
    assert spec.effect is ToolEffect.READ_ONLY
    assert ToolEffect.AGENT_CONTROL.value == "agent_control"


def test_error_hierarchy_and_payloads() -> None:
    assert issubclass(ModelCallError, MLoopError)
    interrupted = AgentLoopInterrupted("user cancel")
    assert interrupted.reason == "user cancel"
    waiting = WaitingForUserInput("need token", payload={"field": "api_key"})
    assert waiting.payload == {"field": "api_key"}
    events = ListEventSink()
    events.emit({"e": 1})
    assert events.events == [{"e": 1}]
