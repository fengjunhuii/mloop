"""D-15 template-termination runtime wiring + F-16 compare --last (M3).

D-15: with no explicit CLI flag, run termination comes from the bound
template's declaration (patience, threshold, dry) and goal-new budget seeds
from the template's budget_rounds; explicit flags always win; a broken
template falls back to spec 5.4 defaults.
F-16: `compare --last` restricts both arms to the most recent rep - pinned
equivalent to the default view on current data shape (latest-per-task), so
the flag stays honest and any future aggregation change must revisit it.
"""

from pathlib import Path

from fake_provider import FakeModelClient

import helpers_m3
from helpers_m3 import build_workspace, cli_json
from mloop import cli
from mloop.assets import TemplateError, TemplateSpec, TerminationPolicy


def test_goal_new_seeds_budget_from_template(tmp_path, monkeypatch) -> None:
    workspace, _goal = build_workspace(tmp_path, monkeypatch, with_pending_approval=False)
    daily = cli_json(["--json", "goal", "new", "--title", "triage", "--eval", "demo-fix",
                      "--template", "daily-triage"])
    store = _store(workspace)
    try:
        goal = store.get_goal(daily["goal_id"])
    finally:
        store.close()
    assert goal["budget_rounds"] == 1  # daily-triage declares budget_rounds=1
    explicit = cli_json(["--json", "goal", "new", "--title", "explicit", "--eval", "demo-fix",
                         "--template", "daily-triage", "--budget-rounds", "5"])
    store = _store(workspace)
    try:
        assert store.get_goal(explicit["goal_id"])["budget_rounds"] == 5
    finally:
        store.close()


def test_run_budget_comes_from_template_seed(tmp_path, monkeypatch) -> None:
    _workspace, _goal = build_workspace(tmp_path, monkeypatch, with_pending_approval=False)
    daily = cli_json(["--json", "goal", "new", "--title", "one round", "--eval", "demo-fix",
                      "--template", "daily-triage"])
    monkeypatch.setattr(cli, "_build_model_client",
                        lambda: FakeModelClient(responses=[helpers_m3._text("noop")] * 8))
    payload = cli_json(["--json", "run", "--goal", daily["goal_id"], "--variant", "tri",
                        "--patience", "9"])
    # budget_rounds=1 from the template: exactly one iteration, then wrap-up
    assert payload["iterations"] == 1
    assert payload["outcome"] == "budget_exhausted"


def test_run_patience_seeded_from_template(tmp_path, monkeypatch) -> None:
    workspace, _goal = build_workspace(tmp_path, monkeypatch, with_pending_approval=False)
    # data-analysis declares patience=2: three straight no-improvement rounds
    # must stop after 2 reverts, without any --patience flag
    goal = cli_json(["--json", "goal", "new", "--title", "data", "--eval", "demo-fix",
                     "--template", "data-analysis"])
    monkeypatch.setattr(cli, "_build_model_client",
                        lambda: FakeModelClient(responses=[helpers_m3._text("nothing to do")] * 12))
    payload = cli_json(["--json", "run", "--goal", goal["goal_id"], "--variant", "da"])
    assert payload["outcome"] == "completed"  # patience stop keeps the run clean
    store = _store(workspace)
    try:
        rows = store.read_ledger(workspace / ".mloop", goal["goal_id"])
    finally:
        store.close()
    assert [row["decision"] for row in rows] == ["keep", "revert", "revert"]
    # the fixture workspace already carries the fixed calculator.py, so the
    # first scored iteration keeps at full marks
    assert rows[0]["signal_value"] == "1.0000"
    # review F-7 (r5): the run payload must carry the calibration summary
    # inline (contract §3) - hand-computed from the decisions asserted above:
    # no work round writes any file, so all three predictions are not_improve;
    # realized keep/revert/revert scores hits only on the two reverts
    assert payload["calibration"]["scoreable"] == 3
    assert payload["calibration"]["hits"] == 2


def test_explicit_patience_overrides_template(tmp_path, monkeypatch) -> None:
    _workspace, _goal = build_workspace(tmp_path, monkeypatch, with_pending_approval=False)
    goal = cli_json(["--json", "goal", "new", "--title", "override", "--eval", "demo-fix",
                     "--template", "data-analysis", "--budget-rounds", "5"])
    monkeypatch.setattr(cli, "_build_model_client",
                        lambda: FakeModelClient(responses=[helpers_m3._text("nothing to do")] * 12))
    payload = cli_json(["--json", "run", "--goal", goal["goal_id"], "--variant", "ov",
                        "--patience", "9"])
    # --patience 9 beats the template's 2: the run rides until the budget
    # gauge fires (4/5 rounds = 80% warn -> F5.2 report_only downgrade)
    assert payload["outcome"] == "report_only"
    assert payload["iterations"] == 4


def test_template_dry_seed_runs_dry(tmp_path, monkeypatch) -> None:
    _workspace, _goal = build_workspace(tmp_path, monkeypatch, with_pending_approval=False)
    goal = cli_json(["--json", "goal", "new", "--title", "dryish", "--eval", "demo-fix"])
    dry_spec = TemplateSpec(
        template_id="optimize-loop", program="p", artifact_slot="a", signals=(),
        ledger="l", termination=TerminationPolicy(dry=True),
    )
    monkeypatch.setattr(cli, "load_template", lambda _tid: dry_spec)
    payload = cli_json(["--json", "run", "--goal", goal["goal_id"], "--variant", "d"])
    assert payload["outcome"] == "dry" and payload["iterations"] == 0


def test_broken_template_falls_back_to_defaults(tmp_path, monkeypatch) -> None:
    workspace, _goal = build_workspace(tmp_path, monkeypatch, with_pending_approval=False)
    goal = cli_json(["--json", "goal", "new", "--title", "broken", "--eval", "demo-fix"])
    monkeypatch.setattr(cli, "load_template", lambda _tid: (_ for _ in ()).throw(TemplateError("boom")))
    monkeypatch.setattr(cli, "_build_model_client",
                        lambda: FakeModelClient(responses=[helpers_m3._text("nothing to do")] * 12))
    payload = cli_json(["--json", "run", "--goal", goal["goal_id"], "--variant", "bk"])
    # spec 5.4 fallback (patience 3): 1 keep + 3 reverts, clean patience stop
    assert payload["outcome"] == "completed"
    store = _store(workspace)
    try:
        rows = store.read_ledger(workspace / ".mloop", goal["goal_id"])
    finally:
        store.close()
    assert len(rows) == 4


def test_compare_last_matches_default_latest_view(tmp_path, monkeypatch) -> None:
    _workspace, goal_id = build_workspace(tmp_path, monkeypatch, with_pending_approval=False)
    full = cli_json(["--json", "compare", f"goal:{goal_id}", "baseline", "candidate"])
    last = cli_json(["--json", "compare", f"goal:{goal_id}", "baseline", "candidate", "--last"])
    # pinned equivalence: on current data shape the default view already shows
    # the latest rep per task, so --last restricts to the same rows
    assert last["variant_a"]["total"] == full["variant_a"]["total"]
    assert last["variant_a"]["completed"] == full["variant_a"]["completed"]
    assert last["drift"] == full["drift"]
    assert last["variant_a"]["mean_score"] == full["variant_a"]["mean_score"]


def _store(workspace: Path):
    from mloop.storage import Store
    return Store(workspace / ".mloop" / "mloop.db")
