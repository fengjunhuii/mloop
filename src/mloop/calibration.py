"""Self-calibration ledger (F4.4, AC-M3-5): predicted-vs-realized per iteration.

Mechanism-level port of the als self-calibrating judge (M8): before scoring,
the reviewer predicts whether the iteration will improve; after the gate
decides, the realized outcome is appended next to the prediction and hit(1/0)
is derived. hit-rate is recomputable from the file alone after >=5 scoreable
iterations. crash/unscored iterations are recorded but never score.

The default predictor is deterministic (a work round that changed no file
cannot improve) and pluggable: callers may substitute a richer predictor by
writing their own predicted value through :func:`append_calibration`.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

PREDICT_IMPROVE = "improve"
PREDICT_NOT_IMPROVE = "not_improve"
PREDICTIONS = (PREDICT_IMPROVE, PREDICT_NOT_IMPROVE)

# realized values mirror the ledger decisions; only keep/revert are scoreable
SCOREABLE_DECISIONS = ("keep", "revert")
REALIZED_VALUES = ("keep", "revert", "crash", "unscored")

CALIBRATION_FILENAME = "calibration.jsonl"


class CalibrationError(ValueError):
    """A calibration row outside the file contract (wrong enum/shape)."""


def predict_iteration(changed_files: list[str]) -> str:
    """Deterministic reviewer prediction, made before scoring (F4.4)."""
    return PREDICT_IMPROVE if changed_files else PREDICT_NOT_IMPROVE


def hit_for(predicted: str, realized: str) -> int | None:
    """1/0 when the pair is scoreable, None when the iteration cannot score."""
    if realized not in SCOREABLE_DECISIONS:
        return None
    realized_prediction = PREDICT_IMPROVE if realized == "keep" else PREDICT_NOT_IMPROVE
    return 1 if predicted == realized_prediction else 0


def validate_calibration_row(row: dict) -> dict:
    """Shape-check one row before it may touch disk (fail loud, not silent)."""
    known = {"iter", "predicted", "realized", "hit", "signal_value", "prev_best", "ts"}
    unknown = set(row) - known
    if unknown:
        raise CalibrationError(f"unknown calibration fields: {sorted(unknown)}")
    missing = {"iter", "predicted", "realized", "signal_value"} - set(row)
    if missing:
        raise CalibrationError(f"missing calibration fields: {sorted(missing)}")
    if not isinstance(row["iter"], int):
        raise CalibrationError("iter must be int")
    if row["predicted"] not in PREDICTIONS:
        raise CalibrationError(f"predicted must be one of {PREDICTIONS}: {row['predicted']!r}")
    if row["realized"] not in REALIZED_VALUES:
        raise CalibrationError(f"realized must be one of {REALIZED_VALUES}: {row['realized']!r}")
    if row["hit"] is not None and row["hit"] not in (0, 1):
        raise CalibrationError("hit must be 0, 1, or null")
    if hit_for(row["predicted"], row["realized"]) != row["hit"]:
        raise CalibrationError("hit inconsistent with predicted/realized")
    return row


def calibration_path(mloop_dir: Path, goal_id: str) -> Path:
    return Path(mloop_dir) / "ledgers" / goal_id / CALIBRATION_FILENAME


def append_calibration(mloop_dir: Path, goal_id: str, row: dict) -> dict:
    """Validate, derive hit when absent, then append exactly one JSON line."""
    row = dict(row)
    if "hit" not in row or row["hit"] is None:
        row["hit"] = hit_for(row["predicted"], row["realized"])
    if "ts" not in row:
        row["ts"] = int(time.time())
    canonical = json.dumps(validate_calibration_row(row), ensure_ascii=False, sort_keys=True)
    path = calibration_path(mloop_dir, goal_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(canonical + "\n")
    return json.loads(canonical)


def read_calibration(mloop_dir: Path, goal_id: str) -> list[dict]:
    path = calibration_path(mloop_dir, goal_id)
    if not path.is_file():
        return []
    rows: list[dict] = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def calibration_summary(rows: list[dict]) -> dict:
    """hit-rate recomputable from the ledger alone (AC-M3-5).

    rate is None until at least one scoreable row exists; ``computable`` is
    the AC's >=5 scoreable-iteration bar (a display flag, not a validity bar).
    """
    scoreable = [row for row in rows if row["realized"] in SCOREABLE_DECISIONS]
    hits = sum(1 for row in scoreable if row["hit"] == 1)
    total = len(scoreable)
    rate = (hits / total) if total else None
    return {
        "iterations_recorded": len(rows),
        "scoreable": total,
        "hits": hits,
        "rate": None if rate is None else round(rate, 4),
        "computable_at": 5,
        "computable": total >= 5,
    }


__all__ = [
    "CALIBRATION_FILENAME",
    "PREDICTIONS",
    "PREDICT_IMPROVE",
    "PREDICT_NOT_IMPROVE",
    "REALIZED_VALUES",
    "SCOREABLE_DECISIONS",
    "CalibrationError",
    "append_calibration",
    "calibration_path",
    "calibration_summary",
    "hit_for",
    "predict_iteration",
    "read_calibration",
    "validate_calibration_row",
]
