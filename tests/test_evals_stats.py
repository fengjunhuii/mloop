"""TASK-9 B3-B5: Wilson oracle, five-state reporting, drift, unclear protocol."""

import io
import json
import sys
from contextlib import redirect_stdout

from mloop import cli
from mloop.evals.model import Criterion, TrialOutcome, TrialRecord
from mloop.evals.stats import (
    CLEAR_RECOMMENDATION,
    LEANING_RECOMMENDATION,
    NO_EVIDENCE_RECOMMENDATION,
    UNCLEAR_RECOMMENDATION,
    VERDICT_CLEAR,
    VERDICT_LEANING,
    VERDICT_LEVELS,
    VERDICT_NO_EVIDENCE,
    VERDICT_RECOMMENDATIONS,
    VERDICT_TOO_CLOSE,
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
    assert payload["verdict_level"] == VERDICT_TOO_CLOSE
    assert payload["verdict_recommendation"] == UNCLEAR_RECOMMENDATION


# ------------------------------------------------ AC-M6-4 four-level verdict


def test_ac_m6_4_four_levels_constructed_offline() -> None:
    # 1. clear: disjoint CIs + >= SMALL_SAMPLE_TASKS
    a_clear = [_trial(f"task-{i:03d}", TrialOutcome.SCORED, 0.0) for i in range(1, 12)]
    b_clear = [_trial(f"task-{i:03d}", TrialOutcome.SCORED, 1.0, variant="b") for i in range(1, 12)]
    r_clear = compare_variants("demo-fix", a_clear, b_clear, name_a="a", name_b="b", total_tasks=11)
    assert r_clear.verdict_level == VERDICT_CLEAR
    assert r_clear.warning_small_sample is False
    assert r_clear.unclear is False
    assert r_clear.verdict_recommendation == CLEAR_RECOMMENDATION

    # 2. leaning: disjoint CIs + warning_small_sample=True (5 < 10)
    a_lean = [_trial(f"task-{i:03d}", TrialOutcome.SCORED, 0.0) for i in range(1, 6)]
    b_lean = [_trial(f"task-{i:03d}", TrialOutcome.SCORED, 1.0, variant="b") for i in range(1, 6)]
    r_lean = compare_variants("demo-fix", a_lean, b_lean, name_a="a", name_b="b", total_tasks=5)
    assert r_lean.verdict_level == VERDICT_LEANING
    assert r_lean.warning_small_sample is True
    assert r_lean.unclear is False
    assert r_lean.verdict_recommendation == LEANING_RECOMMENDATION

    # 3. too_close: overlapping CIs (even with plenty of tasks)
    a_close = [_trial(f"task-{i:03d}", TrialOutcome.SCORED, 1.0) for i in range(1, 12)]
    b_close = [_trial(f"task-{i:03d}", TrialOutcome.SCORED, 1.0, variant="b") for i in range(1, 12)]
    r_close = compare_variants("demo-fix", a_close, b_close, name_a="a", name_b="b", total_tasks=11)
    assert r_close.verdict_level == VERDICT_TOO_CLOSE
    assert r_close.unclear is True
    assert r_close.verdict_recommendation == UNCLEAR_RECOMMENDATION

    # 4a. no_evidence: one side empty
    r_empty = compare_variants("demo-fix", [], b_clear, name_a="a", name_b="b", total_tasks=11)
    assert r_empty.verdict_level == VERDICT_NO_EVIDENCE
    assert r_empty.unclear is True
    assert r_empty.verdict_recommendation == NO_EVIDENCE_RECOMMENDATION

    # 4b. no_evidence: one side has trials but zero scoreable (all EVALUATOR_ERROR)
    a_err = [_trial(f"task-{i:03d}", TrialOutcome.EVALUATOR_ERROR) for i in range(1, 12)]
    r_err = compare_variants("demo-fix", a_err, b_clear, name_a="a", name_b="b", total_tasks=11)
    assert r_err.verdict_level == VERDICT_NO_EVIDENCE
    assert r_err.unclear is True
    assert r_err.verdict_recommendation == NO_EVIDENCE_RECOMMENDATION

    # 4c. no_evidence: right side empty
    r_right_empty = compare_variants("demo-fix", a_clear, [], name_a="a", name_b="b", total_tasks=11)
    assert r_right_empty.verdict_level == VERDICT_NO_EVIDENCE
    assert r_right_empty.unclear is True
    assert r_right_empty.verdict_recommendation == NO_EVIDENCE_RECOMMENDATION

    # 4d. no_evidence: right side has only non-scored trials
    b_nonscored = [
        _trial("task-001", TrialOutcome.RUNTIME_FAILURE, variant="b"),
        _trial("task-002", TrialOutcome.JUDGE_PENDING, variant="b"),
        _trial("task-003", TrialOutcome.UNSCORED, variant="b"),
    ]
    r_right_err = compare_variants("demo-fix", a_clear, b_nonscored, name_a="a", name_b="b", total_tasks=11)
    assert r_right_err.verdict_level == VERDICT_NO_EVIDENCE
    assert r_right_err.unclear is True
    assert r_right_err.verdict_recommendation == NO_EVIDENCE_RECOMMENDATION


def test_ac_m6_4_recommendations_catalog_and_unclear_derivation() -> None:
    assert set(VERDICT_RECOMMENDATIONS.keys()) == set(VERDICT_LEVELS)
    texts = list(VERDICT_RECOMMENDATIONS.values())
    assert all(isinstance(t, str) and t.strip() for t in texts)
    assert len(set(texts)) == len(VERDICT_LEVELS), "all four levels must carry distinct recommendations"

    a_clear = [_trial(f"task-{i:03d}", TrialOutcome.SCORED, 0.0) for i in range(1, 12)]
    b_clear = [_trial(f"task-{i:03d}", TrialOutcome.SCORED, 1.0, variant="b") for i in range(1, 12)]
    a_lean = [_trial(f"task-{i:03d}", TrialOutcome.SCORED, 0.0) for i in range(1, 6)]
    b_lean = [_trial(f"task-{i:03d}", TrialOutcome.SCORED, 1.0, variant="b") for i in range(1, 6)]
    a_close = [_trial(f"task-{i:03d}", TrialOutcome.SCORED, 1.0) for i in range(1, 12)]
    b_close = [_trial(f"task-{i:03d}", TrialOutcome.SCORED, 1.0, variant="b") for i in range(1, 12)]

    cases = [
        compare_variants("demo-fix", a_clear, b_clear, name_a="a", name_b="b", total_tasks=11),
        compare_variants("demo-fix", a_lean, b_lean, name_a="a", name_b="b", total_tasks=5),
        compare_variants("demo-fix", a_close, b_close, name_a="a", name_b="b", total_tasks=11),
        compare_variants("demo-fix", [], b_clear, name_a="a", name_b="b", total_tasks=11),
    ]
    assert [c.verdict_level for c in cases] == list(VERDICT_LEVELS)
    for report in cases:
        expected_unclear = report.verdict_level in (VERDICT_TOO_CLOSE, VERDICT_NO_EVIDENCE)
        assert report.unclear is expected_unclear
        assert report.verdict_recommendation == VERDICT_RECOMMENDATIONS[report.verdict_level]
        if expected_unclear:
            assert report.recommendation == report.verdict_recommendation
        else:
            assert report.recommendation is None


def test_ac_m6_4_render_report_and_cli_human_include_level(tmp_path, monkeypatch) -> None:
    a_clear = [_trial(f"task-{i:03d}", TrialOutcome.SCORED, 0.0) for i in range(1, 12)]
    b_clear = [_trial(f"task-{i:03d}", TrialOutcome.SCORED, 1.0, variant="b") for i in range(1, 12)]
    a_lean = [_trial(f"task-{i:03d}", TrialOutcome.SCORED, 0.0) for i in range(1, 6)]
    b_lean = [_trial(f"task-{i:03d}", TrialOutcome.SCORED, 1.0, variant="b") for i in range(1, 6)]
    a_close = [_trial(f"task-{i:03d}", TrialOutcome.SCORED, 1.0) for i in range(1, 12)]
    b_close = [_trial(f"task-{i:03d}", TrialOutcome.SCORED, 1.0, variant="b") for i in range(1, 12)]

    samples = [
        (compare_variants("demo-fix", a_clear, b_clear, name_a="a", name_b="b", total_tasks=11), CLEAR_RECOMMENDATION),
        (compare_variants("demo-fix", a_lean, b_lean, name_a="a", name_b="b", total_tasks=5), LEANING_RECOMMENDATION),
        (compare_variants("demo-fix", a_close, b_close, name_a="a", name_b="b", total_tasks=11), UNCLEAR_RECOMMENDATION),
        (compare_variants("demo-fix", [], b_lean, name_a="a", name_b="b", total_tasks=5), NO_EVIDENCE_RECOMMENDATION),
    ]
    for report, expected_rec in samples:
        rendered = render_report(report)
        assert report.verdict_level in rendered
        assert expected_rec in rendered
        human = cli.render_human(report_to_json(report))
        assert report.verdict_level in human
        assert expected_rec in human

    # B4: CLI compare exit-code family unchanged (0 on normal/no_evidence, 2 on unknown goal)
    monkeypatch.chdir(tmp_path)
    assert cli.main(["init"]) == 0
    tasks_src = tmp_path / "eval-src"
    (tasks_src / "tasks").mkdir(parents=True)
    (tasks_src / "eval.json").write_text(
        json.dumps({"eval_id": "demo-fix", "signal_type": "tests", "criterion": {"pass_score": 1.0}}),
        encoding="utf-8",
    )
    for i in range(1, 6):
        tid = f"task-{i:03d}"
        (tasks_src / "tasks" / f"{tid}.json").write_text(
            json.dumps({"task_id": tid, "command": [sys.executable, "-c", "pass"]}),
            encoding="utf-8",
        )
    (tasks_src / "judge.py").write_text(
        "import json; print(json.dumps({'outcome': 'scored', 'score': 1.0}))\n",
        encoding="utf-8",
    )
    assert cli.main(["eval", "new", "demo-fix", "--tasks-dir", str(tasks_src)]) == 0
    buf_goal = io.StringIO()
    with redirect_stdout(buf_goal):
        assert cli.main(["--json", "goal", "new", "--title", "t4", "--eval", "demo-fix"]) == 0
    goal_id = json.loads(buf_goal.getvalue())["goal_id"]
    buf_cmp = io.StringIO()
    with redirect_stdout(buf_cmp):
        code = cli.main(["--json", "compare", f"goal:{goal_id}", "baseline", "candidate"])
    assert code == 0
    cmp_payload = json.loads(buf_cmp.getvalue())
    assert cmp_payload["verdict_level"] == VERDICT_NO_EVIDENCE
    assert cmp_payload["unclear"] is True
    buf_human = io.StringIO()
    with redirect_stdout(buf_human):
        assert cli.main(["compare", f"goal:{goal_id}", "baseline", "candidate"]) == 0
    assert VERDICT_NO_EVIDENCE in buf_human.getvalue()
    assert cli.main(["compare", "no-such-goal", "baseline", "candidate"]) == 2

