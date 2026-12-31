"""Loop template assets (F4.1/F4.2; M2 TASK-12).

A template must carry all five elements - program / artifact_slot / signals /
ledger / termination - or loading is refused with the missing element names
(X13). M2 ships the six templates as JSON package data under
``mloop/assets/templates/`` (M1 held Python constants; the migration keeps the
same TemplateSpec surface for callers).
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from mloop.errors import MLoopError

REQUIRED_ELEMENTS = ("program", "artifact_slot", "signals", "ledger", "termination")
SIGNAL_ROLES = ("gate", "metric")
SIGNAL_DIRECTIONS = ("up", "down")
TEMPLATES_DIR = Path(__file__).parent / "templates"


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
    """Declarative stop conditions; a template with none of them set is a
    NEVER STOP template and refuses to load (F4.1 / N4)."""

    patience: int | None = None
    budget_rounds: int | None = None
    threshold: float | None = None
    dry: bool = False

    def has_stop_condition(self) -> bool:
        return bool(
            self.patience is not None
            or self.budget_rounds is not None
            or self.threshold is not None
            or self.dry
        )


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
    if spec.termination is None or not spec.termination.has_stop_condition():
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


def _termination_from_json(data: object) -> TerminationPolicy:
    if not isinstance(data, dict):
        return TerminationPolicy()
    return TerminationPolicy(
        patience=data.get("patience"),
        budget_rounds=data.get("budget_rounds"),
        threshold=data.get("threshold"),
        dry=bool(data.get("dry", False)),
    )


def template_from_json(data: dict) -> TemplateSpec:
    """Build a TemplateSpec from one templates/*.json document."""
    signals = tuple(
        SignalSpec(
            name=str(signal.get("name", "")),
            role=str(signal.get("role", "")),
            direction=str(signal.get("direction", "up")),
        )
        for signal in data.get("signals", [])
    )
    return TemplateSpec(
        template_id=str(data.get("template_id", "")),
        program=str(data.get("program", "")),
        artifact_slot=str(data.get("artifact_slot", "")),
        signals=signals,
        ledger=str(data.get("ledger", "")),
        termination=_termination_from_json(data.get("termination")),
    )


def available_templates() -> list[str]:
    """Template ids present in the package data directory (sorted)."""
    if not TEMPLATES_DIR.is_dir():
        return []
    return sorted(path.stem for path in TEMPLATES_DIR.glob("*.json"))


def load_template(template_id: str) -> TemplateSpec:
    """Load one built-in template from package data with five-element validation."""
    template_file = TEMPLATES_DIR / f"{template_id}.json"
    if not template_file.is_file():
        raise TemplateError(
            f"unknown template: {template_id!r} (available: {', '.join(available_templates())})"
        )
    data = json.loads(template_file.read_text(encoding="utf-8"))
    return validate_template(template_from_json(data))


__all__ = [
    "REQUIRED_ELEMENTS",
    "SIGNAL_DIRECTIONS",
    "SIGNAL_ROLES",
    "SignalSpec",
    "TemplateError",
    "TemplateSpec",
    "TerminationPolicy",
    "available_templates",
    "load_template",
    "template_from_json",
    "validate_template",
]
