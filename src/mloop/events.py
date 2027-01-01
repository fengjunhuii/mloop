"""Loop outcomes, turn results and the event vocabulary (TASK-6).

14 stream-event constants form the kernel's observable surface; EventSink
payloads carry ``event`` plus context keys. Schema stays open on purpose.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum

from mloop.types import TokenUsage

LOOP_STARTED = "loop.started"
TURN_STARTED = "turn.started"
MODEL_CALL_STARTED = "model.call_started"
MODEL_CALL_COMPLETED = "model.call_completed"
MODEL_RETRY = "model.retry"
TOOL_STARTED = "tool.started"
TOOL_COMPLETED = "tool.completed"
TURN_COMPLETED = "turn.completed"
BUDGET_EXHAUSTED = "budget.exhausted"
SUMMARY_STARTED = "summary.started"
CONTEXT_COMPACTED = "context.compacted"
LOOP_WAITING = "loop.waiting"
LOOP_INTERRUPTED = "loop.interrupted"
LOOP_FINISHED = "loop.finished"

EVENT_CONSTANTS = (
    LOOP_STARTED,
    TURN_STARTED,
    MODEL_CALL_STARTED,
    MODEL_CALL_COMPLETED,
    MODEL_RETRY,
    TOOL_STARTED,
    TOOL_COMPLETED,
    TURN_COMPLETED,
    BUDGET_EXHAUSTED,
    SUMMARY_STARTED,
    CONTEXT_COMPACTED,
    LOOP_WAITING,
    LOOP_INTERRUPTED,
    LOOP_FINISHED,
)


class LoopOutcome(str, Enum):
    """Kernel turn outcomes (four-value set)."""

    COMPLETED = "completed"
    WAITING = "waiting"
    INTERRUPTED = "interrupted"
    BUDGET_EXHAUSTED = "budget_exhausted"


@dataclass(frozen=True)
class ToolEvent:
    """One dispatched tool call with its envelope (loop-level record)."""

    name: str
    arguments: dict
    envelope: dict
    call_id: str = ""


@dataclass
class TurnResult:
    """What one AgentLoop.run produced."""

    outcome: LoopOutcome
    text: str = ""
    tool_events: list[ToolEvent] = field(default_factory=list)
    usage: TokenUsage = field(default_factory=TokenUsage)
    rounds_used: int = 0
    stop_reason: str | None = None
    summary: bool = False
