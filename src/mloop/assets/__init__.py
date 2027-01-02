"""Loop template assets (F4.1/F4.2; M2 TASK-12).

A template must carry all five elements - program / artifact_slot / signals /
ledger / termination - or loading is refused with the missing element names
(X13). M2 ships the six templates as JSON package data under
``mloop/assets/templates/`` (M1 held Python constants; the migration keeps the
same TemplateSpec surface for callers).
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path

from mloop.errors import MLoopError

REQUIRED_ELEMENTS = ("program", "artifact_slot", "signals", "ledger", "termination")
SIGNAL_ROLES = ("gate", "metric")
SIGNAL_DIRECTIONS = ("up", "down")
TEMPLATES_DIR = Path(__file__).parent / "templates"
WORKSPACE_TEMPLATES_SUBDIR = "templates"
TEMPLATE_SOURCE_WORKSPACE = "workspace"
TEMPLATE_SOURCE_PACKAGE = "package"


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
        if not signal.name.strip():
            raise TemplateError(
                f"template {spec.template_id!r} has a signal with an empty name"
            )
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


def _field_str(value: object, field_name: str, source_path: Path | None) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    loc = f"{source_path}: " if source_path is not None else ""
    raise TemplateError(
        f"{loc}field {field_name!r} must be a string, got {type(value).__name__}"
    )


def _opt_positive_int(value: object, field_name: str, source_path: Path | None) -> int | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        loc = f"{source_path}: " if source_path is not None else ""
        raise TemplateError(
            f"{loc}termination.{field_name} must be a positive integer, got {value!r}"
        )
    return value


def _opt_finite_float(value: object, field_name: str, source_path: Path | None) -> float | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)):
        loc = f"{source_path}: " if source_path is not None else ""
        raise TemplateError(
            f"{loc}termination.{field_name} must be a finite number, got {value!r}"
        )
    return float(value)


def _termination_from_json(data: object, source_path: Path | None = None) -> TerminationPolicy:
    if data is None:
        return TerminationPolicy()
    if not isinstance(data, dict):
        loc = f"{source_path}: " if source_path is not None else ""
        raise TemplateError(
            f"{loc}field 'termination' must be an object, got {type(data).__name__}"
        )
    raw_dry = data.get("dry", False)
    if raw_dry is None:
        dry = False
    elif isinstance(raw_dry, bool):
        dry = raw_dry
    else:
        loc = f"{source_path}: " if source_path is not None else ""
        raise TemplateError(
            f"{loc}termination.dry must be a boolean, got {raw_dry!r}"
        )
    return TerminationPolicy(
        patience=_opt_positive_int(data.get("patience"), "patience", source_path),
        budget_rounds=_opt_positive_int(data.get("budget_rounds"), "budget_rounds", source_path),
        threshold=_opt_finite_float(data.get("threshold"), "threshold", source_path),
        dry=dry,
    )


def template_from_json(
    data: dict,
    *,
    source_path: Path | None = None,
    default_id: str | None = None,
) -> TemplateSpec:
    """Build a TemplateSpec from one templates/*.json document."""
    if not isinstance(data, dict):
        loc = f"{source_path}: " if source_path is not None else ""
        raise TemplateError(f"{loc}top-level JSON must be an object, got {type(data).__name__}")
    raw_signals = data.get("signals")
    if raw_signals is None:
        signals: tuple[SignalSpec, ...] = ()
    elif isinstance(raw_signals, list):
        parsed_signals: list[SignalSpec] = []
        for idx, signal in enumerate(raw_signals):
            if not isinstance(signal, dict):
                loc = f"{source_path}: " if source_path is not None else ""
                raise TemplateError(
                    f"{loc}signals[{idx}] must be an object, got {type(signal).__name__}"
                )
            raw_dir = signal.get("direction", "up")
            parsed_signals.append(
                SignalSpec(
                    name=_field_str(signal.get("name"), f"signals[{idx}].name", source_path),
                    role=_field_str(signal.get("role"), f"signals[{idx}].role", source_path),
                    direction=_field_str(raw_dir, f"signals[{idx}].direction", source_path),
                )
            )
        signals = tuple(parsed_signals)
    else:
        loc = f"{source_path}: " if source_path is not None else ""
        raise TemplateError(
            f"{loc}field 'signals' must be a list, got {type(raw_signals).__name__}"
        )
    raw_tid = _field_str(data.get("template_id"), "template_id", source_path)
    template_id = raw_tid if raw_tid.strip() else (default_id or "")
    return TemplateSpec(
        template_id=template_id,
        program=_field_str(data.get("program"), "program", source_path),
        artifact_slot=_field_str(data.get("artifact_slot"), "artifact_slot", source_path),
        signals=signals,
        ledger=_field_str(data.get("ledger"), "ledger", source_path),
        termination=_termination_from_json(data.get("termination"), source_path=source_path),
    )


def _discover_mloop_dir(start: Path | None = None) -> Path | None:
    current = (start or Path.cwd()).resolve()
    for parent in (current, *current.parents):
        candidate = parent / ".mloop"
        if candidate.is_dir():
            return candidate
    return None


def workspace_templates_dir(mloop_dir: Path | None = None) -> Path | None:
    """Return ``<mloop_dir>/templates`` (explicit mloop_dir or cwd discovery)."""
    resolved_root = Path(mloop_dir) if mloop_dir is not None else _discover_mloop_dir()
    if resolved_root is None:
        return None
    return resolved_root / WORKSPACE_TEMPLATES_SUBDIR


def _validate_template_id(template_id: str) -> None:
    if (
        not isinstance(template_id, str)
        or not template_id
        or template_id != template_id.strip()
        or "/" in template_id
        or "\\" in template_id
        or ".." in template_id
        or Path(template_id).name != template_id
        or template_id in (".", "..")
    ):
        raise TemplateError(
            f"invalid template id {template_id!r}: must be a single filename stem without path separators"
        )


def resolve_template_path(template_id: str, mloop_dir: Path | None = None) -> tuple[Path, str]:
    """Resolve template JSON path with workspace-first, package-fallback precedence."""
    _validate_template_id(template_id)
    ws_dir = workspace_templates_dir(mloop_dir)
    if ws_dir is not None and ws_dir.is_dir():
        candidate = ws_dir / f"{template_id}.json"
        if candidate.exists() or candidate.is_symlink():
            resolved_base = ws_dir.resolve()
            resolved_file = candidate.resolve()
            if resolved_file.parent != resolved_base:
                raise TemplateError(
                    f"workspace template escapes templates directory: {candidate}"
                )
            if not candidate.is_file():
                raise TemplateError(
                    f"invalid template file {candidate}: expected a regular file"
                )
            return candidate, TEMPLATE_SOURCE_WORKSPACE
    if TEMPLATES_DIR.is_dir():
        candidate = TEMPLATES_DIR / f"{template_id}.json"
        if candidate.is_file():
            resolved_base = TEMPLATES_DIR.resolve()
            resolved_file = candidate.resolve()
            if resolved_file.parent != resolved_base:
                raise TemplateError(
                    f"package template escapes templates directory: {candidate}"
                )
            return candidate, TEMPLATE_SOURCE_PACKAGE
    entries = available_templates(mloop_dir)
    names = ", ".join(entry["template_id"] for entry in entries)
    raise TemplateError(f"unknown template: {template_id!r} (available: {names})")


def available_templates(mloop_dir: Path | None = None) -> list[dict[str, str]]:
    """Merge workspace and package template ids, tagging source (workspace wins on tie)."""
    merged: dict[str, str] = {}
    if TEMPLATES_DIR.is_dir():
        for path in sorted(TEMPLATES_DIR.glob("*.json")):
            if path.is_file():
                merged[path.stem] = TEMPLATE_SOURCE_PACKAGE
    ws_dir = workspace_templates_dir(mloop_dir)
    if ws_dir is not None and ws_dir.is_dir():
        for path in sorted(ws_dir.glob("*.json")):
            if path.is_file():
                merged[path.stem] = TEMPLATE_SOURCE_WORKSPACE
    return [
        {"template_id": template_id, "source": merged[template_id]}
        for template_id in sorted(merged)
    ]


def load_template(template_id: str, mloop_dir: Path | None = None) -> TemplateSpec:
    """Load one template (workspace overrides package) with five-element X13 validation."""
    template_file, _source = resolve_template_path(template_id, mloop_dir=mloop_dir)
    try:
        raw_text = template_file.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        raise TemplateError(f"failed to read template file {template_file}: {error}") from error
    try:
        data = json.loads(raw_text)
    except json.JSONDecodeError as error:
        raise TemplateError(f"invalid JSON in template file {template_file}: {error}") from error
    if not isinstance(data, dict):
        raise TemplateError(
            f"invalid template file {template_file}: top-level JSON must be an object, got {type(data).__name__}"
        )
    try:
        spec = template_from_json(data, source_path=template_file, default_id=template_file.stem)
        return validate_template(spec)
    except TemplateError as error:
        msg = str(error)
        if str(template_file) in msg:
            raise
        raise TemplateError(f"{template_file}: {msg}") from error


__all__ = [
    "REQUIRED_ELEMENTS",
    "SIGNAL_DIRECTIONS",
    "SIGNAL_ROLES",
    "TEMPLATES_DIR",
    "TEMPLATE_SOURCE_PACKAGE",
    "TEMPLATE_SOURCE_WORKSPACE",
    "WORKSPACE_TEMPLATES_SUBDIR",
    "SignalSpec",
    "TemplateError",
    "TemplateSpec",
    "TerminationPolicy",
    "available_templates",
    "load_template",
    "resolve_template_path",
    "template_from_json",
    "validate_template",
    "workspace_templates_dir",
]
