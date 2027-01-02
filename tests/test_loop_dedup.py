"""AC-M6-1: same-id duplicate tool call normalization (dedup layer).

All offline via FakeModelClient. Dispatcher-side execution counters prove the
dispatch decisions; wire pairing proves every tool_use keeps its tool_result.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "fixtures"))

from fake_provider import FakeModelClient, text_response

from mloop.events import TOOL_STARTED
from mloop.llm.anthropic import request_to_wire as anthropic_request_to_wire
from mloop.llm.openai import request_to_wire as openai_request_to_wire
from mloop.llm.types import LLMRequest, LLMResponse, StopReason
from mloop.loop import AgentLoop, LoopConfig, LoopOutcome, conflicting_duplicate_calls
from mloop.messages import Message, ToolCallPart
from mloop.protocols import ListEventSink
from mloop.tools import ToolRegistry
from mloop.types import TokenUsage, ToolEffect, ToolSpec


class _WireValidatingModelClient:
    """FakeModelClient wrapper enforcing both Anthropic and OpenAI wire invariants."""

    def __init__(self, inner: FakeModelClient) -> None:
        self._inner = inner
        self.requests: list[LLMRequest] = []
        self.anthropic_payloads: list[dict] = []
        self.openai_payloads: list[dict] = []

    def complete(self, request: LLMRequest) -> LLMResponse:
        self.requests.append(request)
        self.anthropic_payloads.append(anthropic_request_to_wire(request))
        self.openai_payloads.append(openai_request_to_wire(request))
        return self._inner.complete(request)


def _tool_use_response(*calls: ToolCallPart) -> LLMResponse:
    return LLMResponse(
        parts=tuple(calls),
        stop_reason=StopReason.TOOL_USE,
        usage=TokenUsage(input_tokens=2 * len(calls), output_tokens=len(calls)),
    )


def _counting_registry() -> tuple[ToolRegistry, dict[str, int]]:
    counter = {"echo": 0, "broken": 0}
    registry = ToolRegistry()

    @registry.tool(ToolSpec(name="echo", effect=ToolEffect.READ_ONLY))
    def echo(arguments: dict) -> dict:
        counter["echo"] += 1
        return {"echo": arguments.get("value")}

    @registry.tool(ToolSpec(name="broken", effect=ToolEffect.READ_ONLY))
    def broken(arguments: dict) -> dict:
        counter["broken"] += 1
        raise RuntimeError("tool exploded")

    return registry, counter


def _tool_results(request) -> list:
    return [m for m in request.messages if m.role == "tool"]


# ------------------------------------------------------------------ classify unit


def test_conflicting_duplicate_calls_unit() -> None:
    conflicts = conflicting_duplicate_calls(
        [
            ToolCallPart(id="a", name="echo", arguments={"v": 1}),
            ToolCallPart(id="a", name="echo", arguments={"v": 1}),
            ToolCallPart(id="b", name="echo", arguments={"v": 1}),
            ToolCallPart(id="b", name="echo", arguments={"v": 2}),
            ToolCallPart(id="c", name="echo", arguments={"v": 1}),
            ToolCallPart(id="c", name="broken", arguments={"v": 1}),
            ToolCallPart(id="d", name="echo", arguments={"v": 1}),
            ToolCallPart(id="e", name="echo", arguments={"flag": True}),
            ToolCallPart(id="e", name="echo", arguments={"flag": 1}),
            ToolCallPart(id="f", name="echo", arguments={"nested": [False, {"x": 0}]}),
            ToolCallPart(id="f", name="echo", arguments={"nested": [0, {"x": False}]}),
        ]
    )
    assert conflicts == {"b", "c", "e", "f"}, (
        "identical repeat (a) and unique id (d) are not conflicts; bool vs int (e, f) are JSON conflicts"
    )


# ------------------------------------------------- B1: identical -> dispatch once


def test_ac_m6_1_b1_identical_duplicate_dispatches_once_and_reuses_envelope() -> None:
    registry, counter = _counting_registry()
    fake = FakeModelClient(
        responses=[
            _tool_use_response(
                ToolCallPart(id="c1", name="echo", arguments={"value": 7}),
                ToolCallPart(id="c1", name="echo", arguments={"value": 7}),
            ),
            text_response("done"),
        ]
    )
    client = _WireValidatingModelClient(fake)
    sink = ListEventSink()
    loop = AgentLoop(model=client, dispatcher=registry.dispatcher(), sink=sink, config=LoopConfig(model_name="m"))
    result = loop.run([Message.user("go")])

    assert result.outcome == LoopOutcome.COMPLETED
    assert counter["echo"] == 1, "identical same-id repeats must dispatch exactly once"
    assert len(client.requests) == 2, "no extra model call may be spent on dedup decisions"

    # both duplicate members recorded the shared envelope in TurnResult.tool_events
    assert [e.call_id for e in result.tool_events] == ["c1", "c1"]
    assert result.tool_events[0].envelope == result.tool_events[1].envelope
    assert result.tool_events[0].envelope == {"ok": True, "result": {"echo": 7}, "tool": "echo"}

    # wire-valid 1:1 pairing in conversation history (passes Anthropic + OpenAI wire)
    tool_messages = _tool_results(client.requests[1])
    assert [m.parts[0].call_id for m in tool_messages] == ["c1"]
    assert json.loads(tool_messages[0].parts[0].content) == {"ok": True, "result": {"echo": 7}, "tool": "echo"}
    assert all(m.parts[0].is_error is False for m in tool_messages)

    # observability: one real dispatch -> exactly one tool.started
    assert [e for e in sink.events if e["event"] == TOOL_STARTED] == [{"event": TOOL_STARTED, "tool": "echo", "round": 1}]


# --------------------------------------- B2: conflicting group -> zero dispatch


def test_ac_m6_1_b2_conflicting_arguments_never_dispatch_and_loop_continues() -> None:
    registry, counter = _counting_registry()
    fake = FakeModelClient(
        responses=[
            _tool_use_response(
                ToolCallPart(id="c2", name="echo", arguments={"value": 1}),
                ToolCallPart(id="c2", name="echo", arguments={"value": 2}),
            ),
            text_response("self-healed"),
        ]
    )
    client = _WireValidatingModelClient(fake)
    loop = AgentLoop(model=client, dispatcher=registry.dispatcher())
    result = loop.run([Message.user("go")])

    assert result.outcome == LoopOutcome.COMPLETED, "loop continues after the conflict"
    assert len(client.requests) == 2, "model sees the error envelopes next round"
    assert counter["echo"] == 0, "the whole conflict group dispatches nothing"

    assert len(result.tool_events) == 2
    for event in result.tool_events:
        assert event.envelope["ok"] is False
        assert event.envelope["error_type"] == "duplicate_tool_call_conflict"
        assert "c2" in event.envelope["error"]

    # wire-valid 1:1 pairing in conversation history so Anthropic/OpenAI turn 2 succeeds
    tool_messages = _tool_results(client.requests[1])
    assert [m.parts[0].call_id for m in tool_messages] == ["c2"]
    assert tool_messages[0].parts[0].is_error is True
    assert json.loads(tool_messages[0].parts[0].content)["error_type"] == "duplicate_tool_call_conflict"


def test_ac_m6_1_f9_bool_vs_int_conflict_never_dispatches_and_self_heals() -> None:
    """Review F-9: JSON bool != int (True vs 1) must conflict, not deduplicate."""
    registry, counter = _counting_registry()
    fake = FakeModelClient(
        responses=[
            _tool_use_response(
                ToolCallPart(id="b1", name="echo", arguments={"flag": True}),
                ToolCallPart(id="b1", name="echo", arguments={"flag": 1}),
            ),
            text_response("healed"),
        ]
    )
    client = _WireValidatingModelClient(fake)
    loop = AgentLoop(model=client, dispatcher=registry.dispatcher())
    result = loop.run([Message.user("go")])

    assert result.outcome == LoopOutcome.COMPLETED
    assert counter["echo"] == 0
    assert len(result.tool_events) == 2
    assert all(e.envelope["error_type"] == "duplicate_tool_call_conflict" for e in result.tool_events)


def test_ac_m6_1_f1_wire_validators_accept_both_identical_and_conflict_turn2() -> None:
    """Review F-1: explicit check that Anthropic & OpenAI wire payloads have unique tool ids."""
    registry, _counter = _counting_registry()
    fake = FakeModelClient(
        responses=[
            _tool_use_response(
                ToolCallPart(id="c1", name="echo", arguments={"value": 1}),
                ToolCallPart(id="c1", name="echo", arguments={"value": 1}),
                ToolCallPart(id="c2", name="echo", arguments={"value": 2}),
                ToolCallPart(id="c2", name="echo", arguments={"value": 3}),
            ),
            text_response("all good"),
        ]
    )
    client = _WireValidatingModelClient(fake)
    result = AgentLoop(model=client, dispatcher=registry.dispatcher()).run([Message.user("go")])
    assert result.outcome == LoopOutcome.COMPLETED
    # Turn 2 wire payloads must carry each id exactly once
    turn2_anth = client.anthropic_payloads[1]["messages"]
    tool_use_ids = [b["id"] for b in turn2_anth[1]["content"] if b["type"] == "tool_use"]
    tool_res_ids = [b["tool_use_id"] for b in turn2_anth[2]["content"] if b["type"] == "tool_result"]
    assert tool_use_ids == ["c1", "c2"]
    assert tool_res_ids == ["c1", "c2"]

    turn2_oai = client.openai_payloads[1]["messages"]
    oai_call_ids = [c["id"] for c in turn2_oai[1]["tool_calls"]]
    oai_res_ids = [m["tool_call_id"] for m in turn2_oai if m["role"] == "tool"]
    assert oai_call_ids == ["c1", "c2"]
    assert oai_res_ids == ["c1", "c2"]


def test_ac_m6_1_f1_interrupt_mid_batch_with_duplicates_keeps_unique_tool_events() -> None:
    """Review F-1: mid-batch interrupt with duplicate ids records all remaining calls in tool_events."""
    registry, _counter = _counting_registry()
    fake = FakeModelClient(
        responses=[
            _tool_use_response(
                ToolCallPart(id="c1", name="echo", arguments={"value": 1}),
                ToolCallPart(id="c2", name="echo", arguments={"value": 2}),
                ToolCallPart(id="c2", name="echo", arguments={"value": 2}),
            ),
        ]
    )
    checks = iter([False, False, True])
    loop = AgentLoop(model=fake, dispatcher=registry.dispatcher(), interrupt_check=lambda: next(checks))
    result = loop.run([Message.user("go")])
    assert result.outcome == LoopOutcome.INTERRUPTED
    assert [e.call_id for e in result.tool_events] == ["c1", "c2", "c2"]
    assert result.tool_events[1].envelope["error_type"] == "interrupted"
    assert result.tool_events[2].envelope["error_type"] == "interrupted"


def test_ac_m6_1_b2_conflicting_names_never_dispatch() -> None:
    registry, counter = _counting_registry()
    fake = FakeModelClient(
        responses=[
            _tool_use_response(
                ToolCallPart(id="c3", name="echo", arguments={"value": 1}),
                ToolCallPart(id="c3", name="broken", arguments={"value": 1}),
            ),
            text_response("recovered"),
        ]
    )
    loop = AgentLoop(model=_WireValidatingModelClient(fake), dispatcher=registry.dispatcher())
    result = loop.run([Message.user("go")])

    assert result.outcome == LoopOutcome.COMPLETED
    assert counter["echo"] == 0 and counter["broken"] == 0
    assert all(e.envelope["error_type"] == "duplicate_tool_call_conflict" for e in result.tool_events)


# --------------------------------- B3: distinct ids with same call both execute


def test_ac_m6_1_b3_distinct_ids_with_identical_calls_both_execute() -> None:
    registry, counter = _counting_registry()
    fake = FakeModelClient(
        responses=[
            _tool_use_response(
                ToolCallPart(id="d1", name="echo", arguments={"value": 1}),
                ToolCallPart(id="d2", name="echo", arguments={"value": 1}),
            ),
            text_response("done"),
        ]
    )
    loop = AgentLoop(model=fake, dispatcher=registry.dispatcher())
    result = loop.run([Message.user("go")])

    assert result.outcome == LoopOutcome.COMPLETED
    assert counter["echo"] == 2, "distinct ids are never grouped"
    assert [e.call_id for e in result.tool_events] == ["d1", "d2"]
    assert all(e.envelope == {"ok": True, "result": {"echo": 1}, "tool": "echo"} for e in result.tool_events)


# ------------------------------------------ B4: zero LLM judgment (determinism)


def test_ac_m6_1_b4_triple_identical_repeat_still_single_dispatch() -> None:
    registry, counter = _counting_registry()
    fake = FakeModelClient(
        responses=[
            _tool_use_response(
                ToolCallPart(id="e1", name="echo", arguments={"value": 9}),
                ToolCallPart(id="e1", name="echo", arguments={"value": 9}),
                ToolCallPart(id="e1", name="echo", arguments={"value": 9}),
            ),
            text_response("done"),
        ]
    )
    loop = AgentLoop(model=fake, dispatcher=registry.dispatcher())
    result = loop.run([Message.user("go")])

    assert counter["echo"] == 1
    assert [e.call_id for e in result.tool_events] == ["e1", "e1", "e1"]
    assert len(fake.requests) == 2, "zero additional model calls: classification is local and deterministic"
