"""AgentLoop: the kernel main loop (TASK-6, ITEM-11/12/13).

Per round: pre-deduct budget -> call model (with bounded retries) -> dispatch
tool calls serially through the JSON envelope -> repeat until the model stops
calling tools. Budget exhaustion triggers one tool-less summary round instead
of a work round (AC-M1-3). WaitingForUserInput ends the turn as waiting;
interrupt_check ends it as interrupted. Fully synchronous; tools serial.
"""

from __future__ import annotations

import json
import time
from collections.abc import Callable
from dataclasses import dataclass

from mloop.budget import IterationBudget
from mloop.collaboration import allowed_specs, tool_allowed
from mloop.context.compaction import Compactor
from mloop.context.estimation import estimate_messages_tokens, should_compact
from mloop.errors import ModelCallError, WaitingForUserInput
from mloop.events import (
    BUDGET_EXHAUSTED,
    CONTEXT_COMPACTED,
    LOOP_FINISHED,
    LOOP_INTERRUPTED,
    LOOP_STARTED,
    LOOP_WAITING,
    MODEL_CALL_COMPLETED,
    MODEL_CALL_STARTED,
    MODEL_RETRY,
    SUMMARY_STARTED,
    TOOL_COMPLETED,
    TOOL_STARTED,
    TURN_COMPLETED,
    TURN_STARTED,
    LoopOutcome,
    ToolEvent,
    TurnResult,
)
from mloop.llm.types import LLMRequest, LLMResponse
from mloop.messages import Message, ToolCallPart
from mloop.protocols import (
    DEFAULT_COLLABORATION_MODE,
    CacheStrategy,
    CollaborationMode,
    EventSink,
    InterruptCheck,
    ModelClient,
    NoopCacheStrategy,
    NoopToolDispatcher,
    StaticSystemPrompt,
    SystemPromptProvider,
    ToolDispatcher,
)
from mloop.types import TokenUsage

BUDGET_EXHAUSTED_INSTRUCTION = (
    "Budget exhausted. Do not attempt any further tool work. Summarize the progress so "
    "far: what was tried, what changed, current best result, and the exact next step "
    "for a human or a future run."
)

RETRY_BACKOFF_BASE = 0.5
RETRY_BACKOFF_CAP = 4.0

# AC-M6-2: consecutive same-fingerprint tool errors that trip the fuse within
# one run() call. Fingerprint = (tool name, error_type, whitespace-collapsed
# error text[:200]); any ok envelope or a different fingerprint resets the count.
TOOL_ERROR_FUSE_LIMIT = 3


class FuseTrigger(RuntimeError):
    """AC-M6-2: TOOL_ERROR_FUSE_LIMIT consecutive identical tool errors within
    one run - raised after the current batch is fully enveloped (envelope-all
    intact), so the caller's crash-family wrap-up takes over."""

    def __init__(
        self,
        *,
        tool: str,
        consecutive: int,
        error_type: str,
        usage: TokenUsage | None = None,
    ) -> None:
        super().__init__(f"tool error fuse: {consecutive} consecutive identical errors from {tool}")
        self.tool = tool
        self.consecutive = consecutive
        self.error_type = error_type
        self.usage = usage if usage is not None else TokenUsage()


def _normalized_error_text(raw: object) -> str:
    """Fingerprint text: whitespace-collapsed, first 200 chars (AC-M6-2)."""
    return " ".join(str(raw if raw is not None else "").split())[:200]


Sleeper = Callable[[float], None]


def _default_sleeper(seconds: float) -> None:
    time.sleep(seconds)


def retry_backoff_delay(attempt: int, cap: float = RETRY_BACKOFF_CAP) -> float:
    """Backoff before retry ``attempt`` (1-based): min(2^(attempt-1) * 0.5, cap)."""
    return min(2 ** (attempt - 1) * RETRY_BACKOFF_BASE, cap)


def _json_deep_equal(left: object, right: object) -> bool:
    """JSON-type-strict deep equality (bool != int, unlike Python's True == 1)."""
    if isinstance(left, bool) or isinstance(right, bool):
        return type(left) is type(right) and left == right
    if isinstance(left, dict) and isinstance(right, dict):
        return left.keys() == right.keys() and all(
            _json_deep_equal(left[k], right[k]) for k in left
        )
    if isinstance(left, list) and isinstance(right, list):
        return len(left) == len(right) and all(
            _json_deep_equal(a, b) for a, b in zip(left, right)
        )
    return left == right


def conflicting_duplicate_calls(calls: list[ToolCallPart]) -> set[str]:
    """AC-M6-1: find tool_use ids repeated with CONFLICTING content in one batch.

    Deterministic grouping only (zero LLM judgment). An id whose repeats carry
    a differing name or non-deep-equal JSON arguments is a conflict: the whole
    group dispatches nothing and every member gets a duplicate_tool_call_conflict
    error envelope (model-visible, so the loop can self-heal next round).
    Identical repeats are NOT reported here - envelope reuse for them is the
    dispatch loop's first-occurrence mechanism. Distinct ids are never grouped.
    """
    groups: dict[str, ToolCallPart] = {}
    conflict_ids: set[str] = set()
    for call in calls:
        first = groups.get(call.id)
        if first is None:
            groups[call.id] = call
        elif call.name != first.name or not _json_deep_equal(call.arguments, first.arguments):
            conflict_ids.add(call.id)
    return conflict_ids


@dataclass
class LoopConfig:
    """Kernel call knobs (spec 5.4 defaults)."""

    model_name: str = "mloop"
    max_retries: int = 2
    backoff_base: float = RETRY_BACKOFF_BASE
    backoff_cap: float = RETRY_BACKOFF_CAP
    temperature: float | None = None
    max_tokens: int | None = None
    summary_max_tokens: int = 1024
    # AC-M4-8 (F1.7): context window for should_compact; default mirrors the
    # 5.4 budget_tokens=200000 and triggers at its 70% via should_compact.
    compact_trigger_tokens: int = 200_000


class AgentLoop:
    """Port-adapter kernel: everything injectable, zero runtime dependencies."""

    def __init__(
        self,
        *,
        model: ModelClient,
        dispatcher: ToolDispatcher | None = None,
        system_prompt: SystemPromptProvider | None = None,
        cache: CacheStrategy | None = None,
        sink: EventSink | None = None,
        hooks: object | None = None,
        budget: IterationBudget | None = None,
        collaboration: CollaborationMode = DEFAULT_COLLABORATION_MODE,
        interrupt_check: InterruptCheck | None = None,
        config: LoopConfig | None = None,
        sleeper: Sleeper = _default_sleeper,
    ) -> None:
        self._model = model
        self._dispatcher = dispatcher if dispatcher is not None else NoopToolDispatcher()
        self._system_prompt = system_prompt if system_prompt is not None else StaticSystemPrompt("")
        self._cache = cache if cache is not None else NoopCacheStrategy()
        self._sink = sink
        self._hooks = hooks
        self._budget = budget if budget is not None else IterationBudget()
        self._collaboration = collaboration
        self._interrupt_check = interrupt_check
        self._config = config if config is not None else LoopConfig()
        self._sleeper = sleeper
        self._compactor = Compactor(self._model, model_name=self._config.model_name)

    def _emit(self, event: str, **payload: object) -> None:
        if self._sink is not None:
            record: dict = {"event": event, **payload}
            self._sink.emit(record)

    def _hook(self, name: str, info: dict) -> None:
        if self._hooks is not None:
            getattr(self._hooks, name)(info)

    def _model_call(self, request: LLMRequest) -> LLMResponse:
        """complete() with bounded retries and exponential backoff (0.5s base, 4s cap)."""
        attempts = self._config.max_retries + 1
        last_error: ModelCallError | None = None
        for attempt in range(1, attempts + 1):
            try:
                return self._model.complete(request)
            except ModelCallError as error:
                last_error = error
                if attempt < attempts:
                    delay = min(2 ** (attempt - 1) * self._config.backoff_base, self._config.backoff_cap)
                    self._emit(MODEL_RETRY, attempt=attempt, delay=delay)
                    self._sleeper(delay)
        assert last_error is not None
        raise last_error

    def _check_interrupt(self) -> bool:
        return self._interrupt_check is not None and self._interrupt_check()

    def _dispatch(self, call: ToolCallPart) -> dict:
        spec = next((s for s in self._dispatcher.specs() if s.name == call.name), None)
        if spec is not None and not tool_allowed(self._collaboration, spec):
            return {
                "ok": False,
                "error": f"tool blocked by collaboration mode: {call.name}",
                "error_type": "tool_blocked",
            }
        return self._dispatcher.dispatch(call.name, call.arguments)

    def run(self, initial_messages: list[Message]) -> TurnResult:
        emit_tool_events: list[ToolEvent] = []
        usage_total = TokenUsage()
        messages = list(initial_messages)
        self._emit(LOOP_STARTED, rounds_total=self._budget.rounds_total)
        self._hook("on_loop_start", {"rounds_total": self._budget.rounds_total})

        result = self._run_turns(messages, emit_tool_events, usage_total)
        self._emit(LOOP_FINISHED, outcome=result.outcome.value, rounds_used=result.rounds_used)
        self._hook("on_loop_end", {"outcome": result.outcome.value})
        return result

    def _run_turns(
        self, messages: list[Message], tool_events: list[ToolEvent], usage_total: TokenUsage
    ) -> TurnResult:
        # AC-M6-2: consecutive same-fingerprint tool-error accounting, scoped to
        # this run() call (locals survive across turns; reset on ok / new fingerprint).
        # The trip latches the moment the count reaches the limit - a success
        # later in the SAME batch resets the counting but cannot un-latch it.
        fuse_fingerprint: tuple[str, str, str] | None = None
        fuse_count = 0
        fuse_tripped: FuseTrigger | None = None
        while True:
            if self._check_interrupt():
                self._emit(LOOP_INTERRUPTED)
                return TurnResult(
                    outcome=LoopOutcome.INTERRUPTED,
                    text="",
                    tool_events=tool_events,
                    usage=usage_total,
                    rounds_used=self._budget.rounds_used,
                )
            if not self._budget.consume_round():
                return self._summary_round(messages, tool_events, usage_total)

            # AC-M4-8 (F1.7): before spending a work round, compact if the
            # running message list has reached the trigger. Compaction itself
            # costs one model call (the middle summary) on the same client.
            if should_compact(messages, self._config.compact_trigger_tokens):
                compacted = self._compactor.compact(messages)
                if compacted.summary_text is not None:
                    messages = compacted.messages
                    self._emit(
                        CONTEXT_COMPACTED,
                        removed=compacted.compacted_count,
                        estimated_tokens=estimate_messages_tokens(messages),
                    )

            self._emit(TURN_STARTED, round=self._budget.rounds_used)
            self._hook("on_turn_start", {"round": self._budget.rounds_used})
            self._emit(MODEL_CALL_STARTED, round=self._budget.rounds_used)
            request = LLMRequest(
                model=self._config.model_name,
                messages=messages,
                system=self._system_prompt.build() or None,
                tools=allowed_specs(self._collaboration, list(self._dispatcher.specs())),
                temperature=self._config.temperature,
                max_tokens=self._config.max_tokens,
            )
            response = self._model_call(request)
            self._budget.record_usage(response.usage)
            usage_total = usage_total.add(response.usage)
            self._emit(MODEL_CALL_COMPLETED, round=self._budget.rounds_used, stop=str(response.stop_reason.value))

            calls = [p for p in response.parts if isinstance(p, ToolCallPart)]
            text = "".join(p.text for p in response.parts if hasattr(p, "text"))
            if not calls:
                self._emit(TURN_COMPLETED, round=self._budget.rounds_used)
                self._hook("on_turn_end", {"round": self._budget.rounds_used})
                return TurnResult(
                    outcome=LoopOutcome.COMPLETED,
                    text=text,
                    tool_events=tool_events,
                    usage=usage_total,
                    rounds_used=self._budget.rounds_used,
                    stop_reason=response.stop_reason.value,
                )

            # AC-M6-1: resolve repeated tool_use ids for this batch up front.
            # Wire protocols (Anthropic Messages / OpenAI) require unique tool_use
            # and tool_result ids in conversation history, so assistant parts and
            # appended tool_result messages keep one canonical entry per id while
            # TurnResult.tool_events records every item with its reused/conflict
            # envelope. Reused / conflict-group members do not dispatch and emit
            # no TOOL_STARTED/completed events (same as AC-M4-7 interrupted path).
            conflict_ids = conflicting_duplicate_calls(calls)
            dispatched_envelopes: dict[str, dict] = {}
            resolved_ids: set[str] = set()
            assistant_parts = []
            seen_call_ids: set[str] = set()
            for part in response.parts:
                if isinstance(part, ToolCallPart):
                    if part.id in seen_call_ids:
                        continue
                    seen_call_ids.add(part.id)
                assistant_parts.append(part)
            assistant = Message(
                role="assistant",
                parts=tuple(assistant_parts),
                metadata={"reasoning_blocks": response.reasoning_blocks} if response.reasoning_blocks else {},
            )
            messages.append(assistant)
            waiting_prompt: str | None = None
            for call_index, call in enumerate(calls):
                if self._check_interrupt():
                    self._emit(LOOP_INTERRUPTED)
                    # AC-M4-7: resolve all remaining tool_use blocks with an
                    # "interrupted" envelope (never dispatched); keep wire ids
                    # unique in messages while recording every call in tool_events.
                    envelope = {"ok": False, "error": "interrupted", "error_type": "interrupted"}
                    for remaining in calls[call_index:]:
                        tool_events.append(ToolEvent(name=remaining.name, arguments=remaining.arguments, envelope=envelope, call_id=remaining.id))
                        if remaining.id not in resolved_ids:
                            resolved_ids.add(remaining.id)
                            messages.append(
                                Message.tool_result(
                                    remaining.id,
                                    json.dumps(envelope, ensure_ascii=False),
                                    is_error=True,
                                )
                            )
                    return TurnResult(
                        outcome=LoopOutcome.INTERRUPTED,
                        text=text,
                        tool_events=tool_events,
                        usage=usage_total,
                        rounds_used=self._budget.rounds_used,
                    )
                if call.id in conflict_ids:
                    envelope = {
                        "ok": False,
                        "error": f"duplicate tool_use id with conflicting name/arguments: {call.id}",
                        "error_type": "duplicate_tool_call_conflict",
                    }
                elif call.id in dispatched_envelopes:
                    envelope = dispatched_envelopes[call.id]
                else:
                    self._emit(TOOL_STARTED, tool=call.name, round=self._budget.rounds_used)
                    self._hook("on_tool_start", {"tool": call.name})
                    try:
                        envelope = self._dispatch(call)
                    except WaitingForUserInput as hitl:
                        waiting_prompt = hitl.prompt
                        envelope = {
                            "ok": False,
                            "error": hitl.prompt,
                            "error_type": "waiting_for_user_input",
                        }
                    dispatched_envelopes[call.id] = envelope
                    self._emit(TOOL_COMPLETED, tool=call.name, ok=envelope.get("ok", False))
                    self._hook("on_tool_end", {"tool": call.name, "ok": envelope.get("ok", False)})
                    # AC-M6-2: fuse accounting counts dispatch outcomes (including
                    # collaboration tool_blocked envelopes returned by _dispatch);
                    # dedup reuse and conflict groups never dispatch or re-count.
                    if envelope.get("ok", False):
                        fuse_fingerprint = None
                        fuse_count = 0
                    else:
                        fingerprint = (
                            call.name,
                            str(envelope.get("error_type", "")),
                            _normalized_error_text(envelope.get("error")),
                        )
                        if fingerprint == fuse_fingerprint:
                            fuse_count += 1
                        else:
                            fuse_fingerprint = fingerprint
                            fuse_count = 1
                        if fuse_count >= TOOL_ERROR_FUSE_LIMIT and fuse_tripped is None:
                            fuse_tripped = FuseTrigger(
                                tool=call.name,
                                consecutive=fuse_count,
                                error_type=fingerprint[1],
                                usage=usage_total,
                            )
                tool_events.append(ToolEvent(name=call.name, arguments=call.arguments, envelope=envelope, call_id=call.id))
                if call.id not in resolved_ids:
                    resolved_ids.add(call.id)
                    messages.append(
                        Message.tool_result(
                            call.id,
                            json.dumps(envelope, ensure_ascii=False),
                            is_error=not envelope.get("ok", False),
                        )
                    )
                if waiting_prompt is not None:
                    self._emit(LOOP_WAITING)
                    return TurnResult(
                        outcome=LoopOutcome.WAITING,
                        text=waiting_prompt,
                        tool_events=tool_events,
                        usage=usage_total,
                        rounds_used=self._budget.rounds_used,
                    )
            self._emit(TURN_COMPLETED, round=self._budget.rounds_used)
            self._hook("on_turn_end", {"round": self._budget.rounds_used})
            if fuse_tripped is not None:
                # AC-M6-2: the batch above is fully enveloped (envelope-all
                # intact); stop before spending another model call. The run
                # wrap-up in cli turns this into the crash family with the
                # fuse change text and pauses the goal.
                raise fuse_tripped
            # loop continues: the model sees the tool results next round

    def _summary_round(
        self, messages: list[Message], tool_events: list[ToolEvent], usage_total: TokenUsage
    ) -> TurnResult:
        """AC-M1-3: budget exhausted -> one tool-less summary round, no tools ever run."""
        self._emit(BUDGET_EXHAUSTED)
        self._emit(SUMMARY_STARTED)
        summary_request = LLMRequest(
            model=self._config.model_name,
            messages=[*messages, Message.user(BUDGET_EXHAUSTED_INSTRUCTION)],
            system=self._system_prompt.build() or None,
            tools=[],  # tool-less: the summary round can never execute tools
            max_tokens=self._config.summary_max_tokens,
        )
        response = self._model_call(summary_request)
        self._budget.record_usage(response.usage)
        usage_total = usage_total.add(response.usage)
        text = "".join(p.text for p in response.parts if hasattr(p, "text"))
        return TurnResult(
            outcome=LoopOutcome.BUDGET_EXHAUSTED,
            text=text,
            tool_events=tool_events,
            usage=usage_total,
            rounds_used=self._budget.rounds_used,
            stop_reason=response.stop_reason.value,
            summary=True,
        )
