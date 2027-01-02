"""TASK-6 B1-B7: kernel main loop behaviors, all offline via FakeModelClient."""

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent / "fixtures"))

from fake_provider import FakeModelClient, text_response

from mloop.budget import (
    BudgetState,
    IterationBudget,
    StopDecision,
    TerminationChecker,
    TerminationPolicy,
)
from mloop.errors import ModelCallError, WaitingForUserInput
from mloop.events import (
    BUDGET_EXHAUSTED,
    CONTEXT_COMPACTED,
    EVENT_CONSTANTS,
    LOOP_FINISHED,
    LOOP_STARTED,
    LOOP_WAITING,
    MODEL_RETRY,
    TOOL_COMPLETED,
    TOOL_STARTED,
    LoopOutcome,
)
from mloop.hooks import AgentHooks, CompositeHooks
from mloop.llm.types import LLMResponse, StopReason
from mloop.loop import BUDGET_EXHAUSTED_INSTRUCTION, AgentLoop, LoopConfig, retry_backoff_delay
from mloop.messages import Message, ToolCallPart
from mloop.protocols import CollaborationMode, ListEventSink
from mloop.tools import ToolRegistry
from mloop.types import TokenUsage, ToolEffect, ToolSpec


def _tool_call(id_: str, name: str, arguments: dict) -> LLMResponse:
    return LLMResponse(
        parts=(ToolCallPart(id=id_, name=name, arguments=arguments),),
        stop_reason=StopReason.TOOL_USE,
        usage=TokenUsage(input_tokens=2, output_tokens=1),
    )


def _registry() -> ToolRegistry:
    registry = ToolRegistry()

    @registry.tool(ToolSpec(name="echo", effect=ToolEffect.READ_ONLY))
    def echo(arguments: dict) -> dict:
        return {"echo": arguments["value"]}

    @registry.tool(ToolSpec(name="broken", effect=ToolEffect.READ_ONLY))
    def broken(arguments: dict) -> dict:
        raise RuntimeError("tool exploded")

    @registry.tool(ToolSpec(name="ask_human", effect=ToolEffect.AGENT_CONTROL))
    def ask_human(arguments: dict) -> dict:
        raise WaitingForUserInput("please decide")

    return registry


# ---------------------------------------------------------------- B1 pre-deduct


def test_b1_budget_pre_deducts_before_work() -> None:
    budget = IterationBudget(rounds_total=2)
    assert budget.state == BudgetState.OK
    assert budget.consume_round() is True
    assert budget.rounds_used == 1
    assert budget.consume_round() is True
    assert budget.rounds_used == 2
    assert budget.consume_round() is False  # nothing left BEFORE any further work
    assert budget.rounds_used == 2
    assert budget.state == BudgetState.EXHAUSTED


def test_b1_budget_warn_state_at_80pct() -> None:
    budget = IterationBudget(rounds_total=10)
    for _ in range(8):
        budget.consume_round()
    assert budget.state == BudgetState.WARN  # 8/10 = 80% -> warn
    for _ in range(2):
        budget.consume_round()
    assert budget.state == BudgetState.EXHAUSTED  # 10/10
    assert budget.consume_round() is False


def test_b1_budget_token_exhaustion() -> None:
    budget = IterationBudget(rounds_total=100, tokens_total=10)
    budget.consume_round()
    budget.record_usage(TokenUsage(input_tokens=6, output_tokens=5))
    assert budget.state == BudgetState.EXHAUSTED


# ---------------------------------------------------------------- B2 termination


def test_b2_termination_budget_type() -> None:
    checker = TerminationChecker(TerminationPolicy(patience=99))
    assert checker.evaluate(budget_exhausted=True) == StopDecision(stop=True, reason="budget")
    assert checker.evaluate(budget_exhausted=False).stop is False


def test_b2_termination_patience_type() -> None:
    checker = TerminationChecker(TerminationPolicy(patience=3))
    assert checker.evaluate(no_improvement_rounds=2).stop is False
    decision = checker.evaluate(no_improvement_rounds=3)
    assert decision == StopDecision(stop=True, reason="patience")


def test_b2_termination_threshold_type() -> None:
    checker = TerminationChecker(TerminationPolicy(threshold=0.9))
    assert checker.evaluate(best_score=0.85).stop is False
    assert checker.evaluate(best_score=0.95) == StopDecision(stop=True, reason="threshold")


def test_b2_termination_dry_type_stops_immediately() -> None:
    checker = TerminationChecker(TerminationPolicy(dry=True))
    assert checker.evaluate() == StopDecision(stop=True, reason="dry")
    checker_arg = TerminationChecker()
    assert checker_arg.evaluate(dry=True) == StopDecision(stop=True, reason="dry")


def test_b2_termination_priority_dry_over_budget() -> None:
    checker = TerminationChecker(TerminationPolicy(dry=True))
    assert checker.evaluate(budget_exhausted=True).reason == "dry"


# ---------------------------------------------------------------- B3 model retry


def test_b3_retry_twice_with_backoff_then_success() -> None:
    sleeps: list[float] = []
    attempts: list[int] = []

    class FlakyOnce:
        def complete(self, request):
            attempts.append(1)
            if len(attempts) < 3:
                raise ModelCallError("transient")
            return text_response("recovered")

        def stream(self, request):
            raise NotImplementedError

    sink = ListEventSink()
    loop = AgentLoop(
        model=FlakyOnce(),
        sink=sink,
        sleeper=lambda s: sleeps.append(s),
        config=LoopConfig(model_name="m"),
    )
    result = loop.run([Message.user("go")])
    assert result.outcome == LoopOutcome.COMPLETED
    assert result.text == "recovered"
    assert sleeps == [0.5, 1.0]  # exponential base 0.5, still under the 4s cap
    assert [e["event"] for e in sink.events if e["event"] == MODEL_RETRY] == ["model.retry", "model.retry"]


def test_b3_retry_exhausted_raises_model_call_error() -> None:
    sleeps: list[float] = []

    class AlwaysFails:
        def complete(self, request):
            raise ModelCallError("down")

        def stream(self, request):
            raise NotImplementedError

    loop = AgentLoop(model=AlwaysFails(), sleeper=sleeps.append)
    with pytest.raises(ModelCallError):
        loop.run([Message.user("go")])
    assert sleeps == [0.5, 1.0]
    assert retry_backoff_delay(1) == 0.5
    assert retry_backoff_delay(4) == 4.0  # cap


def test_b3_backoff_delay_capped_at_4s() -> None:
    assert retry_backoff_delay(1) == 0.5
    assert retry_backoff_delay(2) == 1.0
    assert retry_backoff_delay(3) == 2.0
    assert retry_backoff_delay(4) == 4.0
    assert retry_backoff_delay(10) == 4.0


# ---------------------------------------------------------------- B4 tool containment


def test_b4_tool_exception_becomes_error_envelope_message() -> None:
    fake = FakeModelClient(responses=[_tool_call("c1", "broken", {}), text_response("saw the error")])
    loop = AgentLoop(model=fake, dispatcher=_registry().dispatcher())
    result = loop.run([Message.user("go")])
    assert result.outcome == LoopOutcome.COMPLETED
    tool_event = result.tool_events[0]
    assert tool_event.envelope == {"ok": False, "error": "tool exploded", "error_type": "RuntimeError"}
    tool_message = next(m for m in fake.requests[1].messages if m.role == "tool")
    assert tool_message.parts[0].is_error is True
    assert json.loads(tool_message.parts[0].content)["error"] == "tool exploded"


def test_b4_waiting_for_user_input_ends_turn_as_waiting() -> None:
    fake = FakeModelClient(responses=[_tool_call("c2", "ask_human", {})])
    loop = AgentLoop(model=fake, dispatcher=_registry().dispatcher())
    result = loop.run([Message.user("go")])
    assert result.outcome == LoopOutcome.WAITING
    assert result.text == "please decide"
    assert len(fake.requests) == 1  # loop pauses; no further model call in this run


# ---------------------------------------------------------------- B5 interrupt


def test_b5_interrupt_check_stops_loop_before_model_call() -> None:
    fake = FakeModelClient(responses=[text_response("never")])
    loop = AgentLoop(model=fake, interrupt_check=lambda: True)
    result = loop.run([Message.user("go")])
    assert result.outcome == LoopOutcome.INTERRUPTED
    assert len(fake.requests) == 0  # model never called


def test_b5_interrupt_between_tool_and_next_model_call() -> None:
    flags = {"n": 0}

    def interrupt() -> bool:
        flags["n"] += 1
        return flags["n"] >= 2  # first check passes, second hits after tool round

    fake = FakeModelClient(responses=[_tool_call("c3", "echo", {"value": 1})])
    loop = AgentLoop(model=fake, dispatcher=_registry().dispatcher(), interrupt_check=interrupt)
    result = loop.run([Message.user("go")])
    assert result.outcome == LoopOutcome.INTERRUPTED
    assert len(fake.requests) == 1


# ---------------------------------------------------------------- B6 summary round (AC-M1-3)


def test_b6_budget_exhaustion_triggers_toolless_summary_round() -> None:
    fake = FakeModelClient(
        responses=[_tool_call("c4", "echo", {"value": 1}), text_response("final summary text")]
    )
    sink = ListEventSink()
    loop = AgentLoop(
        model=fake,
        dispatcher=_registry().dispatcher(),
        budget=IterationBudget(rounds_total=1),
        sink=sink,
        config=LoopConfig(model_name="m"),
    )
    result = loop.run([Message.user("go")])
    assert result.outcome == LoopOutcome.BUDGET_EXHAUSTED
    assert result.summary is True
    assert result.text == "final summary text"
    assert len(fake.requests) == 2
    summary_request = fake.requests[1]
    assert summary_request.tools == []  # the summary round can never execute tools
    assert any(BUDGET_EXHAUSTED_INSTRUCTION in m.text() for m in summary_request.messages)
    events = [e["event"] for e in sink.events]
    assert BUDGET_EXHAUSTED in events
    assert LOOP_FINISHED in events
    # exactly one tool executed, in the work round only
    assert [e["event"] for e in sink.events if e["event"] == TOOL_STARTED] == ["tool.started"]


def test_b6_summary_round_records_usage_and_keeps_events() -> None:
    fake = FakeModelClient(responses=[text_response("summary only")])
    loop = AgentLoop(model=fake, budget=IterationBudget(rounds_total=0))
    result = loop.run([Message.user("go")])
    assert result.outcome == LoopOutcome.BUDGET_EXHAUSTED
    assert result.usage.input_tokens == 1
    assert result.rounds_used == 0


# ---------------------------------------------------------------- B7 events + hooks


def test_b7_event_constants_fourteen_and_sink_receives_core_flow() -> None:
    # AC-M4-8 added context.compacted as the 14th kernel event constant
    assert len(EVENT_CONSTANTS) == 14
    fake = FakeModelClient(responses=[_tool_call("c5", "echo", {"value": "x"}), text_response("done")])
    sink = ListEventSink()
    loop = AgentLoop(model=fake, dispatcher=_registry().dispatcher(), sink=sink)
    result = loop.run([Message.user("go")])
    names = [e["event"] for e in sink.events]
    assert names[0] == LOOP_STARTED
    assert TOOL_STARTED in names and TOOL_COMPLETED in names
    assert names[-1] == LOOP_FINISHED
    assert result.outcome == LoopOutcome.COMPLETED


def test_b7_hooks_exact_sequence_two_turns() -> None:
    calls: list[str] = []

    class RecordingHooks(AgentHooks):
        def on_loop_start(self, info): calls.append("loop_start")
        def on_turn_start(self, info): calls.append("turn_start")
        def on_tool_start(self, info): calls.append("tool_start")
        def on_tool_end(self, info): calls.append("tool_end")
        def on_turn_end(self, info): calls.append("turn_end")
        def on_loop_end(self, info): calls.append("loop_end")

    fake = FakeModelClient(responses=[_tool_call("c7", "echo", {"value": 1}), text_response("done")])
    loop = AgentLoop(model=fake, dispatcher=_registry().dispatcher(), hooks=RecordingHooks())
    loop.run([Message.user("go")])
    # turn 1 ends after its tool results are appended; turn 2 ends with the text reply
    assert calls == [
        "loop_start",
        "turn_start",
        "tool_start",
        "tool_end",
        "turn_end",
        "turn_start",
        "turn_end",
        "loop_end",
    ]


def test_b7_composite_hooks_fan_out_to_all_children() -> None:
    a: list[str] = []
    b: list[str] = []

    class RecordingHooks(AgentHooks):
        def __init__(self, log: list[str]) -> None:
            self._log = log

        def on_loop_start(self, info): self._log.append("loop_start")
        def on_tool_start(self, info): self._log.append("tool_start")

    fake = FakeModelClient(responses=[_tool_call("c7b", "echo", {"value": 1}), text_response("done")])
    composite = CompositeHooks([RecordingHooks(a), RecordingHooks(b)])
    loop = AgentLoop(model=fake, dispatcher=_registry().dispatcher(), hooks=composite)
    loop.run([Message.user("go")])
    assert a == ["loop_start", "tool_start"]
    assert b == ["loop_start", "tool_start"]


def test_b7_collaboration_blocks_effect_in_request_and_dispatch() -> None:
    fake = FakeModelClient(responses=[_tool_call("c8", "write", {}), text_response("ok")])
    mode = CollaborationMode(name="ro", blocked_effects=frozenset(["repo_mutating"]))
    registry = ToolRegistry()

    @registry.tool(ToolSpec(name="write", effect=ToolEffect.REPO_MUTATING))
    def write(arguments: dict) -> dict:
        return {"written": True}

    sink = ListEventSink()
    loop = AgentLoop(model=fake, dispatcher=registry.dispatcher(), collaboration=mode, sink=sink)
    result = loop.run([Message.user("go")])
    assert fake.requests[0].tools == []  # blocked tool not exposed to the model
    envelope = result.tool_events[0].envelope
    assert envelope == {
        "ok": False,
        "error": "tool blocked by collaboration mode: write",
        "error_type": "tool_blocked",
    }
    assert any(e["event"] == LOOP_WAITING for e in sink.events) is False


def test_b7_loop_waiting_event_only_on_real_hitl() -> None:
    fake = FakeModelClient(responses=[_tool_call("c9", "ask_human", {})])
    sink = ListEventSink()
    loop = AgentLoop(model=fake, dispatcher=_registry().dispatcher(), sink=sink)
    loop.run([Message.user("go")])
    assert any(e["event"] == LOOP_WAITING for e in sink.events)


def test_b5_interrupt_mid_batch_pairs_pending_tool_result() -> None:
    """AC-M4-7 B3: an interrupt inside the per-call loop resolves the pending
    tool_use with an 'interrupted' tool_result (same id) instead of leaving
    the assistant message wire-invalid."""
    two_calls = LLMResponse(
        parts=(
            ToolCallPart(id="cA", name="echo", arguments={"value": 1}),
            ToolCallPart(id="cB", name="echo", arguments={"value": 2}),
        ),
        stop_reason=StopReason.TOOL_USE,
        usage=TokenUsage(input_tokens=4, output_tokens=2),
    )
    fake = FakeModelClient(responses=[two_calls])
    checks = {"n": 0}

    def interrupt() -> bool:
        checks["n"] += 1
        return checks["n"] >= 3  # top-of-loop False, before cA False, before cB True

    loop = AgentLoop(model=fake, dispatcher=_registry().dispatcher(), interrupt_check=interrupt)
    result = loop.run([Message.user("go")])
    assert result.outcome == LoopOutcome.INTERRUPTED
    executed = [e for e in result.tool_events if e.envelope.get("error_type") != "interrupted"]
    synthetic = [e for e in result.tool_events if e.envelope.get("error_type") == "interrupted"]
    assert [e.call_id for e in executed] == ["cA"], "cA dispatched before the interrupt hit"
    assert [e.call_id for e in synthetic] == ["cB"]
    assert synthetic[0].envelope == {"ok": False, "error": "interrupted", "error_type": "interrupted"}


# ------------------------------------------------------ AC-M4-8 compaction wiring


def test_ac_m4_8_loop_compacts_over_threshold_and_continues() -> None:
    # call 1 = compaction summary, call 2 = the work round after compaction
    fake = FakeModelClient(responses=[text_response("summary"), text_response("done")])
    sink = ListEventSink()
    filler = "x" * 120  # ~30 tokens per message; trigger is 0.7 * 50 = 35 tokens
    head0 = Message.system("sys prompt")
    head1 = Message.user("first task " + filler)
    messages = [
        head0,
        head1,
        Message(role="assistant", parts=(ToolCallPart(id="cT", name="echo", arguments={"value": filler}),)),
        Message.tool_result("cT", "tool output " + filler),
        Message.assistant_text("mid answer " + filler),
        Message.user("user 1 " + filler),
        Message.assistant_text("mid 2 " + filler),
        Message.user("user 2 " + filler),
        Message.assistant_text("mid 3 " + filler),
        Message.user("final question " + filler),
    ]

    loop = AgentLoop(
        model=fake,
        sink=sink,
        config=LoopConfig(model_name="m", compact_trigger_tokens=50),
    )
    result = loop.run(list(messages))

    assert result.outcome == LoopOutcome.COMPLETED
    assert any(e["event"] == CONTEXT_COMPACTED for e in sink.events)
    # [0] = compaction summary call (its prompt carries the transcript with the
    # placeholder line); [1] = the work round on the compacted message list
    transcript = fake.requests[0].messages[0].text()
    assert "[tool result omitted: echo]" in transcript
    request = fake.requests[1]
    assert request.messages[0] == head0  # head preserved
    assert request.messages[1] == head1
    texts = "\n".join(m.text() for m in request.messages)
    assert "[compacted context summary]" in texts
    assert request.messages[-1] == messages[-1]  # tail preserved


def test_ac_m4_8_loop_under_threshold_never_compacts() -> None:
    fake = FakeModelClient(responses=[text_response("done")])
    sink = ListEventSink()
    loop = AgentLoop(
        model=fake,
        sink=sink,
        config=LoopConfig(model_name="m", compact_trigger_tokens=50),
    )
    loop.run([Message.user("tiny go")])
    assert any(e["event"] == CONTEXT_COMPACTED for e in sink.events) is False


def test_b5b_interrupt_first_of_three_pairs_all_remaining() -> None:
    """AC-M4-7 residual (M4 gate review R-A-1): an interrupt firing before the
    FIRST of N>=3 tool_use calls must envelope that call and every subsequent
    one - no wire-invalid unpaired tool_use may survive, whatever the batch
    size or interrupt position."""
    three_calls = LLMResponse(
        parts=(
            ToolCallPart(id="c1", name="echo", arguments={"value": 1}),
            ToolCallPart(id="c2", name="echo", arguments={"value": 2}),
            ToolCallPart(id="c3", name="echo", arguments={"value": 3}),
        ),
        stop_reason=StopReason.TOOL_USE,
        usage=TokenUsage(input_tokens=6, output_tokens=3),
    )
    fake = FakeModelClient(responses=[three_calls])
    checks = {"n": 0}

    def interrupt() -> bool:
        checks["n"] += 1
        return checks["n"] >= 2  # top-of-loop False, before c1 True

    loop = AgentLoop(model=fake, dispatcher=_registry().dispatcher(), interrupt_check=interrupt)
    result = loop.run([Message.user("go")])
    assert result.outcome == LoopOutcome.INTERRUPTED
    executed = [e for e in result.tool_events if e.envelope.get("error_type") != "interrupted"]
    synthetic = [e for e in result.tool_events if e.envelope.get("error_type") == "interrupted"]
    assert executed == [], "no call may be dispatched once the interrupt fired"
    assert [e.call_id for e in synthetic] == ["c1", "c2", "c3"]
    for e in synthetic:
        assert e.envelope == {"ok": False, "error": "interrupted", "error_type": "interrupted"}
