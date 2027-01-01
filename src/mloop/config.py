"""mloop.toml consumer (AC-M4-9): workspace-level runner defaults.

Priority is CLI > toml > spec 5.4 defaults (TASK-9 B2, same shape as the D-15
template budget seed - the template slots between CLI and toml where a template
declares a value). Unknown keys are ignored on purpose: the file is
user-authored config and a forward-compatible reader keeps older workspaces
loadable; strictness would break every pre-existing init output.
"""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path

from mloop.errors import ConfigError


@dataclass(frozen=True)
class RunDefaults:
    """Workspace defaults; ``None`` = key absent, caller falls back to spec 5.4."""

    budget_rounds: int | None = None
    budget_tokens: int | None = None
    step_timeout_seconds: int | None = None
    crash_circuit: int | None = None
    unscored_circuit: int | None = None


def _positive_int(table: dict, key: str) -> int | None:
    value = table.get(key)
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ConfigError(f"mloop.toml: {key} must be a positive integer, got {value!r}")
    return value


def load_run_defaults(mloop_dir: Path) -> RunDefaults:
    path = mloop_dir / "mloop.toml"
    if not path.is_file():
        return RunDefaults()
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as error:
        raise ConfigError(f"mloop.toml is not valid TOML: {error}") from error
    budget = data.get("budget") or {}
    runner = data.get("runner") or {}
    if not isinstance(budget, dict) or not isinstance(runner, dict):
        raise ConfigError("mloop.toml: [budget] and [runner] must be tables")
    return RunDefaults(
        budget_rounds=_positive_int(budget, "rounds"),
        budget_tokens=_positive_int(budget, "tokens"),
        step_timeout_seconds=_positive_int(runner, "step_timeout_seconds"),
        crash_circuit=_positive_int(runner, "crash_circuit"),
        unscored_circuit=_positive_int(runner, "unscored_circuit"),
    )
