"""AC-M3-5 (F4.4): calibration ledger - predicted vs realized, hit-rate recomputable.

Unit: prediction source, hit mapping, row validation, summary arithmetic
(hand-computed oracle). Integration: a real 5-iteration run via the CLI leaves
a calibration file whose summary is 3 hits / 5 scoreable = 0.6, computable;
crash rows are recorded but never score.
"""

from pathlib import Path

import pytest

from helpers_m3 import build_workspace, cli_json, run_cli
from mloop.calibration import (
    CalibrationError,
    append_calibration,
    calibration_summary,
    hit_for,
    predict_iteration,
    read_calibration,
)
from mloop.errors import ModelCallError
from mloop.llm.types import LLMResponse


def test_predict_is_change_presence() -> None:
    assert predict_iteration(["a.py"]) == "improve"
    assert predict_iteration([]) == "not_improve"


def test_hit_mapping_oracle() -> None:
    assert hit_for("improve", "keep") == 1
    assert hit_for("improve", "revert") == 0
    assert hit_for("not_improve", "revert") == 1
    assert hit_for("not_improve", "keep") == 0
    assert hit_for("improve", "crash") is None
    assert hit_for("not_improve", "unscored") is None


def test_validate_rejects_bad_rows() -> None:
    nowhere = Path(__file__).parent / ".mloop-nonexistent"
    with pytest.raises(CalibrationError):
        append_calibration(nowhere, "g", {"iter": 0, "predicted": "maybe", "realized": "keep", "signal_value": "1"})
    with pytest.raises(CalibrationError):
        append_calibration(nowhere, "g", {"iter": 0, "predicted": "improve", "realized": "keep", "signal_value": "1", "hit": 0})
    with pytest.raises(CalibrationError):
        append_calibration(nowhere, "g", {"predicted": "improve", "realized": "keep", "signal_value": "1"})


def test_summary_oracle_and_computable_bar() -> None:
    rows = [
        {"iter": 0, "predicted": "improve", "realized": "keep", "hit": 1, "signal_value": "0.4", "prev_best": None},
        {"iter": 1, "predicted": "improve", "realized": "revert", "hit": 0, "signal_value": "0.0", "prev_best": "0.4"},
        {"iter": 2, "predicted": "not_improve", "realized": "crash", "hit": None, "signal_value": "n/a", "prev_best": "0.4"},
    ]
    assert calibration_summary(rows) == {
        "iterations_recorded": 3,
        "scoreable": 2,
        "hits": 1,
        "rate": 0.5,
        "computable_at": 5,
        "computable": False,
    }
    assert calibration_summary([])["rate"] is None
    six = rows + [
        {"iter": 3, "predicted": "not_improve", "realized": "revert", "hit": 1, "signal_value": "0.2", "prev_best": None},
        {"iter": 4, "predicted": "not_improve", "realized": "revert", "hit": 1, "signal_value": "0.2", "prev_best": None},
        {"iter": 5, "predicted": "improve", "realized": "keep", "hit": 1, "signal_value": "0.9", "prev_best": None},
    ]
    computable = calibration_summary(six)
    assert computable["scoreable"] == 5 and computable["hits"] == 4
    assert computable["rate"] == 0.8 and computable["computable"] is True


def test_append_read_roundtrip(tmp_path) -> None:
    row = append_calibration(tmp_path, "g1", {
        "iter": 3, "predicted": "not_improve", "realized": "revert", "signal_value": "0.5", "prev_best": "0.6",
    })
    assert row["hit"] == 1 and "ts" in row
    assert read_calibration(tmp_path, "g1") == [row]


class _RaisingClient:
    """Model client whose every call fails (X1: retries exhaust -> crash row)."""

    def complete(self, request) -> LLMResponse:
        raise ModelCallError("provider down (scripted)")

    def stream(self, request):
        raise ModelCallError("provider down (scripted)")
        yield from ()  # pragma: no cover


def test_ac_m3_5_five_iteration_run_hit_rate_computable(tmp_path, monkeypatch) -> None:
    workspace, goal_id = build_workspace(tmp_path, monkeypatch)
    rows = read_calibration(workspace / ".mloop", goal_id)
    assert len(rows) >= 5, f"expected >=5 calibration rows, got {len(rows)}"
    summary = calibration_summary(rows)
    # hand-computed oracle for the scripted scenario in helpers_m3.build_workspace:
    # baseline (4 rows): not_improve/keep(hit 0), then not_improve/revert x3 (1 each);
    # candidate (5 rows): improve/keep(1), improve/keep(1), not_improve/revert(1),
    # improve/revert(0), improve/revert(0) -> 6 hits / 9 scoreable
    assert summary["scoreable"] == 9
    assert summary["hits"] == 6
    assert summary["rate"] == round(6 / 9, 4)
    assert summary["computable"] is True
    assert [row["realized"] for row in rows][:4] == ["keep", "revert", "revert", "revert"]
    assert [row["realized"] for row in rows][-5:] == ["keep", "keep", "revert", "revert", "revert"]
    assert [row["hit"] for row in rows][-5:] == [1, 1, 1, 0, 0]


def test_crash_iteration_recorded_but_never_scores(tmp_path, monkeypatch) -> None:
    workspace, _goal_id = build_workspace(tmp_path, monkeypatch, with_pending_approval=False)
    monkeypatch.setattr("mloop.cli._build_model_client", lambda: _RaisingClient())
    crash_goal = cli_json(["--json", "goal", "new", "--title", "crash", "--eval", "demo-fix"])["goal_id"]
    exit_code = run_cli(["run", "--goal", crash_goal, "--variant", "crashprov",
                         "--termination", "budget", "--patience", "9"], expect=2)
    assert exit_code == 2  # X1: crash surfaces as environment exit
    rows = read_calibration(workspace / ".mloop", crash_goal)
    assert rows and rows[0]["realized"] == "crash" and rows[0]["hit"] is None
    summary = calibration_summary(rows)
    assert summary["iterations_recorded"] == len(rows)
    assert summary["scoreable"] == 0 and summary["rate"] is None
