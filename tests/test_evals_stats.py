"""TASK-9 B3-B5: Wilson oracle, five-state reporting, drift, unclear protocol."""

from mloop.evals.model import Criterion, TrialOutcome, TrialRecord
from mloop.evals.stats import (
    UNCLEAR_RECOMMENDATION,
    compare_variants,
    escape_report_value,
    latest_trials,
    render_report,
    report_to_json,
    summarize_variant,
    wilson_interval,
)


def _trial(task_id: str, outcome: str, score: float | None = None, *, rep: int = 0, superseded: int = 0, variant: str = "a") -> TrialRecord:
    return TrialRecord(
        trial_id=f"{variant}-{task_id}-{rep}",
        eval_id="demo-fix",
        variant=variant,
        task_id=task_id,
        rep=rep,
        outcome=outcome,
        score=score,
        superseded=superseded,
    )


# ---------------------------------------------------------------- B3 Wilson oracle


def test_b3_wilson_12_of_14_hand_computed() -> None:
    low, high = wilson_interval(12, 14)
    true_rate = 12 / 14  # 0.857142...
    assert low <= true_rate <= high
    # hand-computed bounds (z=1.959963984540054): (0.6007, 0.9600)
    assert abs(low - 0.6007) < 0.002
    assert abs(high - 0.9600) < 0.002


def test_b3_wilson_edges() -> None:
    assert wilson_interval(0, 0) == (0.0, 0.0)
    low0, high0 = wilson_interval(0, 10)
    assert low0 == 0.0 and high0 < 0.31
    low1, high1 = wilson_interval(10, 10)
    assert low1 > 0.69 and high1 == 1.0
    low, high = wilson_interval(5, 10)
    assert abs(low - 0.2366) < 0.002 and abs(high - 0.7634) < 0.002  # 5/10 hand-computed


def test_b3_wilson_interval_always_contains_point_estimate() -> None:
    for successes in range(15):
        low, high = wilson_interval(successes, 14)
        assert low <= successes / 14 <= high


# ---------------------------------------------------------------- B4 variant stats


def test_b4_latest_trials_drop_superseded_rows() -> None:
    old = _trial("task-001", TrialOutcome.SCORED, 0.0, rep=0, superseded=1)
    new = _trial("task-001", TrialOutcome.SCORED, 1.0, rep=1)
    other = _trial("task-002", TrialOutcome.SCORED, 1.0)
    rows = latest_trials([old, new, other])
    assert [t.task_id for t in rows] == ["task-001", "task-002"]
    assert rows[0].rep == 1 and rows[0].score == 1.0


def test_b4_five_states_counted_single_column() -> None:
    trials = [
        _trial("task-001", TrialOutcome.SCORED, 1.0),
        _trial("task-002", TrialOutcome.SCORED, 1.0),
        _trial("task-003", TrialOutcome.JUDGE_PENDING),
        _trial("task-004", TrialOutcome.EVALUATOR_ERROR),
        _trial("task-005", TrialOutcome.RUNTIME_FAILURE),
        _trial("task-006", TrialOutcome.UNSCORED),
    ]
    stat = summarize_variant("cand", trials, criterion=Criterion())
    assert stat.completed == 2
    assert stat.total == 6
    assert stat.state_counts[TrialOutcome.JUDGE_PENDING] == 1
    assert stat.state_counts[TrialOutcome.EVALUATOR_ERROR] == 1
    assert stat.state_counts[TrialOutcome.RUNTIME_FAILURE] == 1
    assert stat.state_counts[TrialOutcome.UNSCORED] == 1
    low, high = stat.ci_low, stat.ci_high
    assert low <= 2 / 6 <= high


def test_b4_non_scored_trials_excluded_from_success_counts() -> None:
    trials = [
        _trial("task-001", TrialOutcome.SCORED, 1.0),
        _trial("task-002", TrialOutcome.EVALUATOR_ERROR),
        _trial("task-003", TrialOutcome.RUNTIME_FAILURE),
    ]
    stat = summarize_variant("cand", trials)
    assert stat.completed == 1
    assert stat.mean_score == 1.0


# ---------------------------------------------------------------- B4/B5 report


def test_b4_compare_drift_lists_flipped_tasks() -> None:
    a = [_trial("task-001", TrialOutcome.SCORED, 1.0), _trial("task-002", TrialOutcome.SCORED, 0.0)]
    b = [_trial("task-001", TrialOutcome.SCORED, 1.0, variant="b"), _trial("task-002", TrialOutcome.SCORED, 1.0, variant="b")]
    report = compare_variants("demo-fix", a, b, name_a="a", name_b="b")
    assert report.drift == [{"task_id": "task-002", "a": False, "b": True}]


def test_b4_small_sample_warning_below_ten_tasks() -> None:
    a = [_trial(f"task-00{i}", TrialOutcome.SCORED, 1.0) for i in range(1, 6)]
    b = [_trial(f"task-00{i}", TrialOutcome.SCORED, 1.0, variant="b") for i in range(1, 6)]
    report = compare_variants("demo-fix", a, b, name_a="a", name_b="b")
    assert report.warning_small_sample is True  # 5 < 10
    assert report.unclear is True  # identical perfect intervals overlap
    assert report.recommendation == UNCLEAR_RECOMMENDATION


def test_b4_clear_result_no_recommendation() -> None:
    a = [_trial(f"task-00{i}", TrialOutcome.SCORED, 0.0) for i in range(1, 12)]
    b = [_trial(f"task-00{i}", TrialOutcome.SCORED, 1.0, variant="b") for i in range(1, 12)]
    report = compare_variants("demo-fix", a, b, name_a="a", name_b="b")
    assert report.warning_small_sample is False
    assert report.unclear is False  # [0,0.28] vs [0.72,1] disjoint
    assert report.recommendation is None


def test_b5_render_report_escapes_pipes_and_backticks(tmp_path) -> None:
    evil_variant = "var|iant`x"
    a = [_trial(f"task-00{i}", TrialOutcome.SCORED, 1.0) for i in range(1, 6)]
    b = [_trial(f"task-00{i}", TrialOutcome.SCORED, 1.0, variant=evil_variant) for i in range(1, 6)]
    report = compare_variants("de|mon`", a, b, name_a="a", name_b=evil_variant)
    rendered = render_report(report)
    assert "var|iant" not in rendered
    assert "var\\|iant" in rendered
    assert "`x" not in rendered.replace("\\`", "")
    assert escape_report_value("a|b`c") == "a\\|b\\`c"
    payload = report_to_json(report)
    assert payload["eval_id"] == "de|mon`"  # json keeps raw; text render escapes


def test_b5_json_report_shape() -> None:
    a = [_trial("task-001", TrialOutcome.SCORED, 1.0)]
    b = [_trial("task-001", TrialOutcome.SCORED, 0.0, variant="b")]
    payload = report_to_json(compare_variants("demo-fix", a, b, name_a="a", name_b="b"))
    assert payload["eval_id"] == "demo-fix"
    assert payload["variant_a"]["completed"] == 1
    assert payload["variant_b"]["completed"] == 0
    assert len(payload["variant_a"]["ci"]) == 2
    assert isinstance(payload["drift"], list)
