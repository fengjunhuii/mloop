"""IterationBudget (pre-deduct) and the four termination types (TASK-6, ITEM-10).

Budget semantics: a round is consumed BEFORE its work happens (先扣后干), so
exhaustion is detected before the model call, triggering the tool-less summary
round instead. Termination kinds: budget / patience / threshold / dry.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from mloop.types import TokenUsage

WARN_RATIO = 0.8  # spec 5.4: budget warn threshold = 80%


class BudgetState:
    """Three-value budget state names (ok / warn / exhausted)."""

    OK = "ok"
    WARN = "warn"
    EXHAUSTED = "exhausted"


@dataclass
class IterationBudget:
    """Pre-deducted round/token budget."""

    rounds_total: int = 8
    tokens_total: int = 200_000
    rounds_used: int = 0
    tokens_used: int = 0

    def consume_round(self) -> bool:
        """Pre-deduct one work round; False when nothing is left."""
        if self.rounds_used >= self.rounds_total:
            return False
        self.rounds_used += 1
        return True

    def record_usage(self, usage: TokenUsage) -> None:
        self.tokens_used += usage.input_tokens + usage.output_tokens

    @property
    def rounds_remaining(self) -> int:
        return max(0, self.rounds_total - self.rounds_used)

    @property
    def state(self) -> str:
        if self.rounds_used >= self.rounds_total or self.tokens_used >= self.tokens_total:
            return BudgetState.EXHAUSTED
        ratio = max(
            self.rounds_used / self.rounds_total if self.rounds_total else 0.0,
            self.tokens_used / self.tokens_total if self.tokens_total else 0.0,
        )
        return BudgetState.WARN if ratio >= WARN_RATIO else BudgetState.OK


@dataclass(frozen=True)
class StopDecision:
    """Result of one termination evaluation."""

    stop: bool
    reason: str | None = None


@dataclass
class TerminationPolicy:
    """Config for patience / threshold / dry; budget lives in IterationBudget."""

    patience: int = 3
    threshold: float | None = None
    dry: bool = False
    direction: str = "up"


@dataclass
class TerminationChecker:
    """Judges the four termination types from run state (pure, no I/O)."""

    policy: TerminationPolicy = field(default_factory=TerminationPolicy)

    def evaluate(
        self,
        *,
        dry: bool = False,
        budget_exhausted: bool = False,
        tokens_exhausted: bool = False,
        no_improvement_rounds: int = 0,
        best_score: float | None = None,
    ) -> StopDecision:
        p = self.policy
        if dry or p.dry:
            return StopDecision(stop=True, reason="dry")
        if budget_exhausted:
            return StopDecision(stop=True, reason="budget")
        if tokens_exhausted:
            return StopDecision(stop=True, reason="budget")
        if p.threshold is not None and best_score is not None:
            reached = best_score <= p.threshold if p.direction == "down" else best_score >= p.threshold
            if reached:
                return StopDecision(stop=True, reason="threshold")
        if no_improvement_rounds >= p.patience:
            return StopDecision(stop=True, reason="patience")
        return StopDecision(stop=False, reason=None)
