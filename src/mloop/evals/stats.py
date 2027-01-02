"""Wilson 95% CI and comparison reports (TASK-9, ITEM-21; spec F3.5).

Five trial states stay separate columns and never feed the score aggregates.
Data names (task ids, variant names) are escaped before entering report text.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from mloop.evals.model import Criterion, TrialOutcome, TrialRecord

Z_95 = 1.959963984540054
SMALL_SAMPLE_TASKS = 10
UNCLEAR_RECOMMENDATION = "结果不清晰:双侧各加 4 reps 后重新比较"

# AC-M6-4: four-level compare verdict with per-level recommendation catalog.
# "unclear" stays derived (= verdict_level in {too_close, no_evidence}) and the
# legacy "recommendation" field keeps None for clear/leaning so M1 snapshots
# stay unchanged while "verdict_recommendation" carries every level's text.
VERDICT_CLEAR = "clear"
VERDICT_LEANING = "leaning"
VERDICT_TOO_CLOSE = "too_close"
VERDICT_NO_EVIDENCE = "no_evidence"
VERDICT_LEVELS = (
    VERDICT_CLEAR,
    VERDICT_LEANING,
    VERDICT_TOO_CLOSE,
    VERDICT_NO_EVIDENCE,
)
CLEAR_RECOMMENDATION = "明确结论:双侧 CI 分离且样本充足"
LEANING_RECOMMENDATION = "倾向性结论:双侧 CI 分离但样本偏小,建议各加 4 reps 复核"
NO_EVIDENCE_RECOMMENDATION = "无证据可比:至少一侧没有可评分任务,先补跑再比较"
VERDICT_RECOMMENDATIONS: dict[str, str] = {
    VERDICT_CLEAR: CLEAR_RECOMMENDATION,
    VERDICT_LEANING: LEANING_RECOMMENDATION,
    VERDICT_TOO_CLOSE: UNCLEAR_RECOMMENDATION,
    VERDICT_NO_EVIDENCE: NO_EVIDENCE_RECOMMENDATION,
}


def wilson_interval(successes: int, total: int, z: float = Z_95) -> tuple[float, float]:
    """Wilson score interval at the given z (hand-computed oracle in tests)."""
    if total <= 0:
        return (0.0, 0.0)
    p = successes / total
    z2 = z * z
    n = float(total)
    denom = 1.0 + z2 / n
    center = (p + z2 / (2 * n)) / denom
    half = (z * math.sqrt(p * (1 - p) / n + z2 / (4 * n * n))) / denom
    low = round(max(0.0, center - half), 12)
    high = round(min(1.0, center + half), 12)
    return (low, high)


@dataclass
class VariantStat:
    """One arm of the comparison; non-scored trials are listed, never merged."""

    variant: str
    completed: int = 0
    total: int = 0
    ci_low: float = 0.0
    ci_high: float = 0.0
    mean_score: float | None = None
    state_counts: dict = field(default_factory=dict)


def latest_trials(trials: list[TrialRecord]) -> list[TrialRecord]:
    """Latest non-superseded row per task (rerun marks old rows superseded=1)."""
    best: dict[str, TrialRecord] = {}
    for trial in trials:
        if trial.superseded:
            continue
        current = best.get(trial.task_id)
        if current is None or trial.rep > current.rep:
            best[trial.task_id] = trial
    return [best[task_id] for task_id in sorted(best)]


def summarize_variant(
    variant: str, trials: list[TrialRecord], criterion: Criterion | None = None
) -> VariantStat:
    pass_score = criterion.pass_score if criterion is not None else 1.0
    rows = latest_trials(trials)
    scored = [t for t in rows if t.outcome == TrialOutcome.SCORED and t.score is not None]
    successes = [t for t in scored if t.score is not None and t.score >= pass_score]
    stat = VariantStat(variant=variant, completed=len(successes), total=len(rows))
    stat.ci_low, stat.ci_high = wilson_interval(len(successes), len(rows))
    score_values = []
    for trial in scored:
        if trial.score is not None:
            score_values.append(float(trial.score))
    if score_values:
        stat.mean_score = sum(score_values) / len(score_values)
    for state in TrialOutcome.ALL:
        stat.state_counts[state] = sum(1 for t in rows if t.outcome == state)
    return stat


@dataclass
class CompareReport:
    """Comparison of two variants on one frozen eval."""

    eval_id: str
    variant_a: VariantStat
    variant_b: VariantStat
    drift: list[dict] = field(default_factory=list)
    warning_small_sample: bool = False
    unclear: bool = False
    recommendation: str | None = None
    verdict_level: str = VERDICT_NO_EVIDENCE
    verdict_recommendation: str = NO_EVIDENCE_RECOMMENDATION


def compare_variants(
    eval_id: str,
    trials_a: list[TrialRecord],
    trials_b: list[TrialRecord],
    *,
    name_a: str,
    name_b: str,
    criterion: Criterion | None = None,
    total_tasks: int | None = None,
) -> CompareReport:
    stat_a = summarize_variant(name_a, trials_a, criterion)
    stat_b = summarize_variant(name_b, trials_b, criterion)
    tasks_a = {t.task_id: t for t in latest_trials(trials_a)}
    tasks_b = {t.task_id: t for t in latest_trials(trials_b)}
    pass_score = criterion.pass_score if criterion is not None else 1.0
    drift: list[dict] = []
    for task_id in sorted(set(tasks_a) | set(tasks_b)):
        ta = tasks_a.get(task_id)
        tb = tasks_b.get(task_id)
        sa = ta is not None and ta.outcome == TrialOutcome.SCORED and ta.score is not None and ta.score >= pass_score
        sb = tb is not None and tb.outcome == TrialOutcome.SCORED and tb.score is not None and tb.score >= pass_score
        if sa != sb:
            drift.append({"task_id": task_id, name_a: sa, name_b: sb})
    task_total = total_tasks if total_tasks is not None else max(len(tasks_a), len(tasks_b))
    warning = task_total < SMALL_SAMPLE_TASKS
    scored_a = sum(
        1 for t in tasks_a.values() if t.outcome == TrialOutcome.SCORED and t.score is not None
    )
    scored_b = sum(
        1 for t in tasks_b.values() if t.outcome == TrialOutcome.SCORED and t.score is not None
    )
    overlap = stat_a.total > 0 and stat_b.total > 0 and (
        stat_a.ci_low <= stat_b.ci_high and stat_b.ci_low <= stat_a.ci_high
    )
    if scored_a == 0 or scored_b == 0:
        verdict_level = VERDICT_NO_EVIDENCE
    elif overlap:
        verdict_level = VERDICT_TOO_CLOSE
    elif warning:
        verdict_level = VERDICT_LEANING
    else:
        verdict_level = VERDICT_CLEAR
    unclear = verdict_level in (VERDICT_TOO_CLOSE, VERDICT_NO_EVIDENCE)
    verdict_recommendation = VERDICT_RECOMMENDATIONS[verdict_level]
    legacy_recommendation = verdict_recommendation if unclear else None
    return CompareReport(
        eval_id=eval_id,
        variant_a=stat_a,
        variant_b=stat_b,
        drift=drift,
        warning_small_sample=warning,
        unclear=unclear,
        recommendation=legacy_recommendation,
        verdict_level=verdict_level,
        verdict_recommendation=verdict_recommendation,
    )


def escape_report_value(value: str) -> str:
    """Report-injection escaping: names lose their pipe and backtick powers."""
    return value.replace("|", "\\|").replace("`", "\\`")


def render_report(report: CompareReport) -> str:
    def render_stat(stat: VariantStat) -> str:
        name = escape_report_value(stat.variant)
        mean = f"{stat.mean_score:.3f}" if stat.mean_score is not None else "n/a"
        pending = stat.state_counts.get(TrialOutcome.JUDGE_PENDING, 0)
        errors = stat.state_counts.get(TrialOutcome.EVALUATOR_ERROR, 0)
        failures = stat.state_counts.get(TrialOutcome.RUNTIME_FAILURE, 0)
        unscored = stat.state_counts.get(TrialOutcome.UNSCORED, 0)
        return (
            f"{name}: completed {stat.completed}/{stat.total}, "
            f"Wilson 95% CI [{stat.ci_low:.3f}, {stat.ci_high:.3f}], mean {mean}; "
            f"judge_pending={pending} evaluator_error={errors} runtime_failure={failures} unscored={unscored}"
        )

    lines = [
        (
            f"compare {escape_report_value(report.eval_id)}: "
            f"{escape_report_value(report.variant_a.variant)} vs {escape_report_value(report.variant_b.variant)}"
        ),
        render_stat(report.variant_a),
        render_stat(report.variant_b),
    ]
    if report.drift:
        lines.append(f"route drift: {len(report.drift)} task(s) flipped outcome")
        for entry in report.drift:
            lines.append(f"  - {escape_report_value(str(entry['task_id']))}")
    else:
        lines.append("route drift: none")
    if report.warning_small_sample:
        lines.append(f"warning: fewer than {SMALL_SAMPLE_TASKS} tasks; treat with care")
    lines.append(f"verdict: {report.verdict_level} — {report.verdict_recommendation}")
    return "\n".join(lines)


def report_to_json(report: CompareReport) -> dict:
    def stat_json(stat: VariantStat) -> dict:
        return {
            "variant": stat.variant,
            "completed": stat.completed,
            "total": stat.total,
            "ci": [round(stat.ci_low, 6), round(stat.ci_high, 6)],
            "mean_score": None if stat.mean_score is None else round(stat.mean_score, 6),
            "state_counts": dict(stat.state_counts),
        }

    return {
        "eval_id": report.eval_id,
        "variant_a": stat_json(report.variant_a),
        "variant_b": stat_json(report.variant_b),
        "drift": report.drift,
        "warning_small_sample": report.warning_small_sample,
        "unclear": report.unclear,
        "recommendation": report.recommendation,
        "verdict_level": report.verdict_level,
        "verdict_recommendation": report.verdict_recommendation,
    }
