"""Loop template assets (TASK-13, ITEM-26; spec F4.1).

A template must carry all five elements - program / artifact_slot / signals /
ledger / termination - or loading is refused with the missing element names
(X13). Templates are Python constants in M1; M2 moves them to JSON assets.
"""

from __future__ import annotations

from dataclasses import dataclass

from mloop.errors import MLoopError

REQUIRED_ELEMENTS = ("program", "artifact_slot", "signals", "ledger", "termination")
SIGNAL_ROLES = ("gate", "metric")
SIGNAL_DIRECTIONS = ("up", "down")


class TemplateError(MLoopError):
    """Refusal to load a template that misses required elements (X13)."""


@dataclass(frozen=True)
class SignalSpec:
    """One feedback signal: gate signals must pass, metric signals must move
    in their declared direction (up = higher is better, down = lower is better)."""

    name: str
    role: str  # "gate" | "metric"
    direction: str = "up"


@dataclass(frozen=True)
class TerminationPolicy:
    """Plateau + budget termination defaults; goal-level flags may override."""

    patience: int = 3
    budget_rounds: int = 8


@dataclass(frozen=True)
class TemplateSpec:
    """Five-element template spec (F4.1): missing any element refuses load."""

    template_id: str
    program: str
    artifact_slot: str
    signals: tuple[SignalSpec, ...]
    ledger: str
    termination: TerminationPolicy | None


def validate_template(spec: TemplateSpec) -> TemplateSpec:
    """Refuse templates missing any of the five elements, naming each (X13)."""
    missing: list[str] = []
    if not spec.program.strip():
        missing.append("program")
    if not spec.artifact_slot.strip():
        missing.append("artifact slot")
    if not spec.signals:
        missing.append("feedback signal")
    if not spec.ledger.strip():
        missing.append("run ledger")
    if spec.termination is None:
        missing.append("termination")
    if missing:
        raise TemplateError(
            f"template {spec.template_id!r} missing required elements: {missing} (X13)"
        )
    for signal in spec.signals:
        if signal.role not in SIGNAL_ROLES:
            raise TemplateError(
                f"template {spec.template_id!r} signal {signal.name!r} has unknown role "
                f"{signal.role!r} (allowed: {SIGNAL_ROLES})"
            )
        if signal.direction not in SIGNAL_DIRECTIONS:
            raise TemplateError(
                f"template {spec.template_id!r} signal {signal.name!r} has unknown direction "
                f"{signal.direction!r} (allowed: {SIGNAL_DIRECTIONS})"
            )
    return spec


def load_template(template_id: str) -> TemplateSpec:
    """Built-in registry lookup with five-element validation (deferred import
    keeps optimize_loop importable without a package-level import cycle)."""
    from mloop.assets.optimize_loop import OPTIMIZE_LOOP

    if template_id == OPTIMIZE_LOOP.template_id:
        return validate_template(OPTIMIZE_LOOP)
    raise TemplateError(f"unknown template: {template_id!r} (available: optimize-loop)")


__all__ = [
    "REQUIRED_ELEMENTS",
    "SIGNAL_DIRECTIONS",
    "SIGNAL_ROLES",
    "SignalSpec",
    "TemplateError",
    "TemplateSpec",
    "TerminationPolicy",
    "load_template",
    "validate_template",
]
