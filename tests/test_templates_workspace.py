"""AC-M6-5 (TASK-5): workspace custom template loading, override, X13 refusal, and goal new e2e."""

from __future__ import annotations

import io
import json
import sys
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import pytest

from mloop import cli
from mloop.assets import (
    TEMPLATE_SOURCE_PACKAGE,
    TEMPLATE_SOURCE_WORKSPACE,
    TemplateError,
    available_templates,
    load_template,
    resolve_template_path,
)
from mloop.budget import StopDecision, TerminationChecker, TerminationPolicy
from mloop.cli import UsageError
from mloop.projection import goals_payload
from mloop.storage import Store

BUILTIN_SIX = (
    "auto-experiment",
    "claim-verify",
    "daily-triage",
    "data-analysis",
    "optimize-loop",
    "pr-babysitter",
)


def _valid_template_dict(
    template_id: str,
    *,
    budget_rounds: int | None = 5,
    patience: int | None = 2,
    direction: str = "down",
    dry: bool = False,
) -> dict:
    return {
        "template_id": template_id,
        "program": f"Workspace custom program for {template_id}",
        "artifact_slot": "src/custom_target.py",
        "signals": [
            {"name": "tests_green", "role": "gate", "direction": "up"},
            {"name": "latency_ms", "role": "metric", "direction": direction},
        ],
        "ledger": ".mloop/ledgers/<goal_id>/ledger.jsonl custom workspace ledger",
        "termination": {
            "budget_rounds": budget_rounds,
            "patience": patience,
            "threshold": None,
            "dry": dry,
        },
    }


def _write_json(path: Path, payload: object) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def test_b1_workspace_template_loads_explicit_and_auto_discovered(tmp_path: Path, monkeypatch) -> None:
    mloop_dir = tmp_path / ".mloop"
    _write_json(mloop_dir / "templates" / "latency-tune.json", _valid_template_dict("latency-tune", budget_rounds=6))

    spec_explicit = load_template("latency-tune", mloop_dir=mloop_dir)
    assert spec_explicit.template_id == "latency-tune"
    assert spec_explicit.artifact_slot == "src/custom_target.py"
    assert spec_explicit.signals[1].direction == "down"
    assert spec_explicit.termination is not None
    assert spec_explicit.termination.budget_rounds == 6

    # Auto-discovery from workspace root (cwd-only, matching cli.find_mloop_dir)
    monkeypatch.chdir(tmp_path)
    assert load_template("latency-tune") == spec_explicit

    # Review F-3: a nested subdirectory without its own .mloop/ must NOT leak ancestor templates
    nested = tmp_path / "src" / "deep"
    nested.mkdir(parents=True)
    monkeypatch.chdir(nested)
    with pytest.raises(UsageError):
        cli.find_mloop_dir()
    with pytest.raises(TemplateError):
        load_template("latency-tune")
    assert all(e["template_id"] != "latency-tune" for e in available_templates())

    # Omitting template_id in JSON falls back to filename stem
    no_id = _valid_template_dict("ignored")
    no_id.pop("template_id")
    _write_json(mloop_dir / "templates" / "stem-fallback.json", no_id)
    spec_stem = load_template("stem-fallback", mloop_dir=mloop_dir)
    assert spec_stem.template_id == "stem-fallback"


def test_b1_workspace_without_templates_dir_falls_back_to_package(tmp_path: Path, monkeypatch) -> None:
    mloop_dir = tmp_path / ".mloop"
    mloop_dir.mkdir()
    monkeypatch.chdir(tmp_path)

    spec = load_template("optimize-loop")
    assert spec.template_id == "optimize-loop"
    assert spec.termination is not None and spec.termination.budget_rounds == 8
    entries = available_templates()
    assert [e["template_id"] for e in entries] == list(BUILTIN_SIX)
    assert all(e["source"] == TEMPLATE_SOURCE_PACKAGE for e in entries)


def test_b3_workspace_overrides_builtin_and_fails_closed_when_invalid(tmp_path: Path) -> None:
    mloop_dir = tmp_path / ".mloop"
    override_path = _write_json(
        mloop_dir / "templates" / "optimize-loop.json",
        _valid_template_dict("optimize-loop", budget_rounds=12, patience=5),
    )

    resolved_path, source = resolve_template_path("optimize-loop", mloop_dir=mloop_dir)
    assert resolved_path == override_path
    assert source == TEMPLATE_SOURCE_WORKSPACE

    spec = load_template("optimize-loop", mloop_dir=mloop_dir)
    assert spec.program.startswith("Workspace custom program")
    assert spec.termination is not None
    assert spec.termination.budget_rounds == 12
    assert spec.termination.patience == 5

    # Fail-closed: an invalid workspace override must refuse, never silently fall back to package
    bad_override = _valid_template_dict("optimize-loop")
    bad_override.pop("termination")
    _write_json(override_path, bad_override)
    with pytest.raises(TemplateError) as exc_info:
        load_template("optimize-loop", mloop_dir=mloop_dir)
    message = str(exc_info.value)
    assert str(override_path) in message
    assert "termination" in message
    assert "X13" in message


def test_b4_available_templates_merges_sources_and_zero_code_execution(tmp_path: Path) -> None:
    mloop_dir = tmp_path / ".mloop"
    tpl_dir = mloop_dir / "templates"
    tpl_dir.mkdir(parents=True)

    _write_json(tpl_dir / "custom-alpha.json", _valid_template_dict("custom-alpha"))
    _write_json(tpl_dir / "optimize-loop.json", _valid_template_dict("optimize-loop", budget_rounds=9))

    # Dropping a .py file in templates/ must never execute or register as a template
    sentinel = tmp_path / "executed.txt"
    (tpl_dir / "evil_side_effect.py").write_text(
        f"from pathlib import Path\nPath({str(sentinel)!r}).write_text('pwned', encoding='utf-8')\n",
        encoding="utf-8",
    )

    entries = available_templates(mloop_dir=mloop_dir)
    by_id = {entry["template_id"]: entry["source"] for entry in entries}

    assert len(entries) == len(BUILTIN_SIX) + 1
    assert len(by_id) == len(entries), "overridden template id must appear once"
    assert by_id["custom-alpha"] == TEMPLATE_SOURCE_WORKSPACE
    assert by_id["optimize-loop"] == TEMPLATE_SOURCE_WORKSPACE
    for builtin in BUILTIN_SIX:
        if builtin != "optimize-loop":
            assert by_id[builtin] == TEMPLATE_SOURCE_PACKAGE
    assert "evil_side_effect" not in by_id
    assert not sentinel.exists()


def test_b2_invalid_workspace_templates_refused_with_file_path_and_reason(tmp_path: Path) -> None:
    mloop_dir = tmp_path / ".mloop"
    tpl_dir = mloop_dir / "templates"
    tpl_dir.mkdir(parents=True)

    # 1. Each of the five required elements missing -> X13 + element label + file path
    missing_cases = [
        ("program", "program"),
        ("artifact_slot", "artifact slot"),
        ("signals", "feedback signal"),
        ("ledger", "run ledger"),
        ("termination", "termination"),
    ]
    for key, expected_label in missing_cases:
        data = _valid_template_dict(f"miss-{key}")
        data.pop(key)
        bad_file = _write_json(tpl_dir / f"miss-{key}.json", data)
        with pytest.raises(TemplateError) as exc_info:
            load_template(f"miss-{key}", mloop_dir=mloop_dir)
        msg = str(exc_info.value)
        assert str(bad_file) in msg
        assert expected_label in msg
        assert "X13" in msg

    # 2. Never-stop termination (all null / dry=False) -> X13 + file path
    never_stop = _valid_template_dict("never-stop", budget_rounds=None, patience=None, dry=False)
    ns_file = _write_json(tpl_dir / "never-stop.json", never_stop)
    with pytest.raises(TemplateError) as exc_info:
        load_template("never-stop", mloop_dir=mloop_dir)
    assert str(ns_file) in str(exc_info.value)
    assert "termination" in str(exc_info.value)

    # 3. Invalid signal role / direction / empty name
    bad_role = _valid_template_dict("bad-role")
    bad_role["signals"] = [{"name": "s1", "role": "boss", "direction": "up"}]
    role_file = _write_json(tpl_dir / "bad-role.json", bad_role)
    with pytest.raises(TemplateError) as exc_info:
        load_template("bad-role", mloop_dir=mloop_dir)
    assert str(role_file) in str(exc_info.value)
    assert "role" in str(exc_info.value)

    bad_dir = _valid_template_dict("bad-dir")
    bad_dir["signals"] = [{"name": "s1", "role": "metric", "direction": "sideways"}]
    dir_file = _write_json(tpl_dir / "bad-dir.json", bad_dir)
    with pytest.raises(TemplateError) as exc_info:
        load_template("bad-dir", mloop_dir=mloop_dir)
    assert str(dir_file) in str(exc_info.value)
    assert "direction" in str(exc_info.value)

    empty_sig = _valid_template_dict("empty-sig")
    empty_sig["signals"] = [{"name": "   ", "role": "gate", "direction": "up"}]
    esig_file = _write_json(tpl_dir / "empty-sig.json", empty_sig)
    with pytest.raises(TemplateError) as exc_info:
        load_template("empty-sig", mloop_dir=mloop_dir)
    assert str(esig_file) in str(exc_info.value)

    # 4. Malformed JSON syntax -> TemplateError with file path
    syntax_file = tpl_dir / "syntax-bad.json"
    syntax_file.write_text("{not valid json", encoding="utf-8")
    with pytest.raises(TemplateError) as exc_info:
        load_template("syntax-bad", mloop_dir=mloop_dir)
    assert str(syntax_file) in str(exc_info.value)

    # 5. Non-object JSON top-level -> TemplateError with file path
    list_file = tpl_dir / "list-top.json"
    list_file.write_text("[1, 2, 3]", encoding="utf-8")
    with pytest.raises(TemplateError) as exc_info:
        load_template("list-top", mloop_dir=mloop_dir)
    assert str(list_file) in str(exc_info.value)

    # 6. Wrong field types (null program, non-list signals, non-positive budget_rounds, string dry)
    type_cases = [
        ("null-prog", {**_valid_template_dict("null-prog"), "program": None}),
        ("str-signals", {**_valid_template_dict("str-signals"), "signals": "not-a-list"}),
        ("zero-budget", _valid_template_dict("zero-budget", budget_rounds=0)),
        ("bool-patience", {**_valid_template_dict("bool-patience"), "termination": {"patience": True}}),
        ("str-dry", {**_valid_template_dict("str-dry"), "termination": {"dry": "false"}}),
        ("str-term", {**_valid_template_dict("str-term"), "termination": "never"}),
    ]
    for tid, payload in type_cases:
        bad_file = _write_json(tpl_dir / f"{tid}.json", payload)
        with pytest.raises(TemplateError) as exc_info:
            load_template(tid, mloop_dir=mloop_dir)
        assert str(bad_file) in str(exc_info.value), tid

    # 7. Path traversal / invalid template ids refused
    for bad_id in ("../evil", "a/b", "a\\b", "..", ".", "", " spaced "):
        with pytest.raises(TemplateError):
            load_template(bad_id, mloop_dir=mloop_dir)


def test_b6_builtin_six_templates_zero_regression(tmp_path: Path) -> None:
    mloop_dir = tmp_path / ".mloop"
    _write_json(mloop_dir / "templates" / "extra-custom.json", _valid_template_dict("extra-custom"))

    for builtin in BUILTIN_SIX:
        spec = load_template(builtin, mloop_dir=mloop_dir)
        assert spec.template_id == builtin
        assert spec.termination is not None and spec.termination.has_stop_condition()


def test_b6_goal_new_run_and_projection_e2e_with_workspace_templates(
    tmp_path: Path, monkeypatch
) -> None:
    monkeypatch.chdir(tmp_path)
    assert cli.main(["init"]) == 0
    mloop_dir = tmp_path / ".mloop"
    tpl_dir = mloop_dir / "templates"

    # 1. Custom workspace template with budget_rounds=2 and dry=False
    _write_json(tpl_dir / "ws-fast.json", _valid_template_dict("ws-fast", budget_rounds=2, patience=1))
    # 2. Same-name workspace override of built-in optimize-loop with budget_rounds=4
    _write_json(tpl_dir / "optimize-loop.json", _valid_template_dict("optimize-loop", budget_rounds=4, patience=2))
    # 3. Dry workspace template with direction=down
    _write_json(tpl_dir / "ws-dry.json", _valid_template_dict("ws-dry", budget_rounds=3, direction="down", dry=True))
    # 4. Invalid workspace template (missing termination)
    bad_data = _valid_template_dict("ws-broken")
    bad_data.pop("termination")
    bad_file = _write_json(tpl_dir / "ws-broken.json", bad_data)

    # goal new consumes workspace template budget_rounds without --budget-rounds
    buf_fast = io.StringIO()
    with redirect_stdout(buf_fast):
        rc_fast = cli.main(["--json", "goal", "new", "--title", "custom fast", "--template", "ws-fast"])
    assert rc_fast == 0
    fast_id = json.loads(buf_fast.getvalue())["goal_id"]

    # goal new uses overridden workspace optimize-loop (budget_rounds=4 instead of package's 8)
    buf_ovr = io.StringIO()
    with redirect_stdout(buf_ovr):
        rc_ovr = cli.main(["--json", "goal", "new", "--title", "override opt", "--template", "optimize-loop"])
    assert rc_ovr == 0
    ovr_id = json.loads(buf_ovr.getvalue())["goal_id"]

    # Minimal eval source for dry run (keep hard gate requires a bound eval)
    eval_src = tmp_path / "eval-src"
    (eval_src / "tasks").mkdir(parents=True)
    _write_json(
        eval_src / "eval.json",
        {"eval_id": "demo-dry", "signal_type": "tests", "criterion": {"pass_score": 1.0}},
    )
    for idx in range(1, 6):
        tid = f"task-{idx:03d}"
        _write_json(
            eval_src / "tasks" / f"{tid}.json",
            {"task_id": tid, "command": [sys.executable, "-c", "pass"]},
        )
    (eval_src / "judge.py").write_text(
        "import json; print(json.dumps({'outcome': 'scored', 'score': 1.0}))\n",
        encoding="utf-8",
    )
    assert cli.main(["eval", "new", "demo-dry", "--tasks-dir", str(eval_src)]) == 0

    # goal new uses dry workspace template
    buf_dry = io.StringIO()
    with redirect_stdout(buf_dry):
        rc_dry = cli.main(
            ["--json", "goal", "new", "--title", "dry custom", "--template", "ws-dry", "--eval", "demo-dry"]
        )
    assert rc_dry == 0
    dry_id = json.loads(buf_dry.getvalue())["goal_id"]

    store = Store(mloop_dir / "mloop.db")
    try:
        fast_goal = store.get_goal(fast_id)
        ovr_goal = store.get_goal(ovr_id)
        dry_goal = store.get_goal(dry_id)
        assert fast_goal is not None and fast_goal["template_id"] == "ws-fast" and fast_goal["budget_rounds"] == 2
        assert ovr_goal is not None and ovr_goal["template_id"] == "optimize-loop" and ovr_goal["budget_rounds"] == 4
        assert dry_goal is not None and dry_goal["template_id"] == "ws-dry" and dry_goal["budget_rounds"] == 3

        # goal new with invalid workspace template exits 2, prints file path + reason, inserts nothing
        before_count = len(store.list_goals())
        err_buf = io.StringIO()
        with redirect_stderr(err_buf):
            rc_bad = cli.main(["goal", "new", "--title", "broken", "--template", "ws-broken"])
        assert rc_bad == 2
        assert str(bad_file) in err_buf.getvalue()
        assert "termination" in err_buf.getvalue()
        assert len(store.list_goals()) == before_count
    finally:
        store.close()

    # run resolves workspace dry template without explicit --termination flag
    buf_run = io.StringIO()
    with redirect_stdout(buf_run):
        rc_run = cli.main(["--json", "run", "--goal", dry_id, "--variant", "v1"])
    assert rc_run == 0
    run_payload = json.loads(buf_run.getvalue())
    assert run_payload["outcome"] == "dry"

    # projection honors workspace template's direction=down when picking best from ledger
    ledger_file = mloop_dir / "ledgers" / fast_id / "ledger.jsonl"
    ledger_file.parent.mkdir(parents=True, exist_ok=True)
    ledger_file.write_text(
        json.dumps({"iter": 0, "change": "c0", "signal_value": "120.0", "decision": "keep", "best_pointer": 0})
        + "\n"
        + json.dumps({"iter": 1, "change": "c1", "signal_value": "45.0", "decision": "keep", "best_pointer": 1})
        + "\n"
        + json.dumps({"iter": 2, "change": "c2", "signal_value": "90.0", "decision": "keep", "best_pointer": 2})
        + "\n",
        encoding="utf-8",
    )
    payload = goals_payload(mloop_dir)
    fast_proj = next(g for g in payload["goals"] if g["goal_id"] == fast_id)
    assert fast_proj["best"] is not None
    assert fast_proj["best"]["iter"] == 1
    assert fast_proj["best"]["signal_value"] == "45.0"


def test_review_f2_down_metric_threshold_terminates_when_at_or_below(tmp_path: Path) -> None:
    """Review F-2: docs/loop-authoring.md latency-tune.json (direction=down, threshold=50.0)
    must NOT stop at 90.0ms and MUST stop at <=50.0ms."""
    mloop_dir = tmp_path / ".mloop"
    tpl_file = _write_json(
        mloop_dir / "templates" / "latency-tune.json",
        {
            "template_id": "latency-tune",
            "program": "Optimize p95 latency",
            "artifact_slot": "src/handlers/",
            "signals": [
                {"name": "unit_tests", "role": "gate", "direction": "up"},
                {"name": "p95_latency_ms", "role": "metric", "direction": "down"},
            ],
            "ledger": ".mloop/ledgers/<goal_id>/ledger.jsonl",
            "termination": {"budget_rounds": 6, "patience": 2, "threshold": 50.0, "dry": False},
        },
    )
    spec = load_template("latency-tune", mloop_dir=mloop_dir)
    assert spec.termination is not None and spec.termination.threshold == 50.0
    metric = next(s for s in spec.signals if s.role == "metric")
    checker = TerminationChecker(
        TerminationPolicy(
            patience=spec.termination.patience or 3,
            threshold=spec.termination.threshold,
            dry=spec.termination.dry,
            direction=metric.direction,
        )
    )
    assert checker.evaluate(best_score=90.0) == StopDecision(stop=False, reason=None)
    assert checker.evaluate(best_score=50.0) == StopDecision(stop=True, reason="threshold")
    assert checker.evaluate(best_score=40.0) == StopDecision(stop=True, reason="threshold")
    assert tpl_file.is_file()


def test_review_f6_listing_and_loader_consistency_case_dir_trap_and_double_dot(tmp_path: Path) -> None:
    """Review F-6: available_templates and load_template agree on case-folding,
    directory traps, escaping symlinks, and stems containing '..'."""
    mloop_dir = tmp_path / ".mloop"
    tpl_dir = mloop_dir / "templates"
    tpl_dir.mkdir(parents=True)

    # 1. Case-insensitive workspace override must collapse to one workspace entry (no duplicate package entry)
    _write_json(tpl_dir / "Optimize-Loop.json", _valid_template_dict("Optimize-Loop", budget_rounds=11))
    entries = available_templates(mloop_dir=mloop_dir)
    opt_entries = [e for e in entries if e["template_id"].lower() == "optimize-loop"]
    assert len(opt_entries) == 1, f"case override must not duplicate package entry: {opt_entries}"
    assert opt_entries[0]["source"] == TEMPLATE_SOURCE_WORKSPACE
    assert load_template("optimize-loop", mloop_dir=mloop_dir).termination is not None
    assert load_template("optimize-loop", mloop_dir=mloop_dir).termination.budget_rounds == 11
    assert load_template("Optimize-Loop", mloop_dir=mloop_dir).termination.budget_rounds == 11

    # 2. Legitimate stem containing '..' (not a path traversal segment) works in both listing and loading
    _write_json(tpl_dir / "v1..2.json", _valid_template_dict("v1..2", budget_rounds=3))
    assert any(e["template_id"] == "v1..2" and e["source"] == TEMPLATE_SOURCE_WORKSPACE for e in available_templates(mloop_dir))
    assert load_template("v1..2", mloop_dir=mloop_dir).termination.budget_rounds == 3

    # 3. Directory trap named optimize-loop.json shadows package (listing omits it; loader fails closed)
    (tpl_dir / "Optimize-Loop.json").unlink()
    (tpl_dir / "optimize-loop.json").mkdir()
    entries_after_trap = available_templates(mloop_dir=mloop_dir)
    assert all(e["template_id"].lower() != "optimize-loop" for e in entries_after_trap)
    with pytest.raises(TemplateError, match="expected a regular file"):
        load_template("optimize-loop", mloop_dir=mloop_dir)

    # 4. Escaping symlink (simulated via resolve() when OS denies unprivileged symlinks)
    outside = _write_json(tmp_path / "outside.json", _valid_template_dict("escape-tpl"))
    link_path = tpl_dir / "escape-tpl.json"
    try:
        link_path.symlink_to(outside)
    except OSError:
        # Unprivileged Windows: materialize a directory entry so glob("*.json")
        # yields link_path, then redirect its resolve() target outside tpl_dir.
        link_path.write_text("{}", encoding="utf-8")
        from pathlib import Path as _Path

        real_resolve = _Path.resolve

        def _fake_resolve(self: Path, strict: bool = False) -> Path:
            if self == link_path:
                return outside.resolve()
            return real_resolve(self, strict=strict)

        with pytest.MonkeyPatch.context() as mp:
            mp.setattr(_Path, "resolve", _fake_resolve)
            assert all(e["template_id"] != "escape-tpl" for e in available_templates(mloop_dir))
            with pytest.raises(TemplateError, match="escapes templates directory"):
                resolve_template_path("escape-tpl", mloop_dir=mloop_dir)
    else:
        assert all(e["template_id"] != "escape-tpl" for e in available_templates(mloop_dir))
        with pytest.raises(TemplateError, match="escapes templates directory"):
            resolve_template_path("escape-tpl", mloop_dir=mloop_dir)


def test_review_f2_cli_run_down_metric_threshold_does_not_stop_at_worse_score(
    tmp_path: Path, monkeypatch
) -> None:
    """Review F-2 e2e: CLI run with direction=down and threshold=50 continues at 90ms and stops at 40ms."""
    sys.path.insert(0, str(Path(__file__).parent / "fixtures"))
    from fake_provider import FakeModelClient, text_response

    monkeypatch.chdir(tmp_path)
    assert cli.main(["init"]) == 0
    mloop_dir = tmp_path / ".mloop"
    _write_json(
        mloop_dir / "templates" / "latency-tune.json",
        {
            "template_id": "latency-tune",
            "program": "Optimize latency",
            "artifact_slot": "calculator.py",
            "signals": [
                {"name": "unit_tests", "role": "gate", "direction": "up"},
                {"name": "p95_latency_ms", "role": "metric", "direction": "down"},
            ],
            "ledger": ".mloop/ledgers/<goal_id>/ledger.jsonl",
            "termination": {"budget_rounds": 4, "patience": 3, "threshold": 50.0, "dry": False},
        },
    )
    eval_src = tmp_path / "eval-src"
    (eval_src / "tasks").mkdir(parents=True)
    (eval_src / "reference").mkdir()
    (eval_src / "start").mkdir()
    (eval_src / "shortcut").mkdir()
    (eval_src / "reference" / "calculator.py").write_text("def add(a, b):\n    return a + b\n", encoding="utf-8")
    (eval_src / "start" / "calculator.py").write_text("def add(a, b):\n    raise NotImplementedError\n", encoding="utf-8")
    (eval_src / "shortcut" / "calculator.py").write_text("def add(a, b):\n    return 0\n", encoding="utf-8")
    _write_json(
        eval_src / "eval.json",
        {
            "eval_id": "lat-eval",
            "signal_type": "metric",
            "criterion": {"min_score": 0.0, "pass_score": 200.0},
            "shortcut_overlay": "shortcut",
        },
    )
    for idx in range(1, 6):
        tid = f"task-{idx:03d}"
        _write_json(eval_src / "tasks" / f"{tid}.json", {"task_id": tid, "command": [sys.executable, "-c", "pass"]})
    (tmp_path / "calculator.py").write_text("def add(a, b):\n    raise NotImplementedError\n", encoding="utf-8")
    (eval_src / "judge.py").write_text(
        "import json, pathlib, sys\n"
        "ws = pathlib.Path(sys.argv[sys.argv.index('--workspace') + 1])\n"
        "lat = ws / 'latency.txt'\n"
        "if lat.is_file():\n"
        "    val = float(lat.read_text(encoding='utf-8').strip())\n"
        "elif 'return a + b' in (ws / 'calculator.py').read_text(encoding='utf-8'):\n"
        "    val = 200.0\n"
        "else:\n"
        "    val = 0.0\n"
        "print(json.dumps({'outcome': 'scored', 'score': val}))\n",
        encoding="utf-8",
    )
    assert cli.main(["eval", "new", "lat-eval", "--tasks-dir", str(eval_src)]) == 0
    eval_dir = mloop_dir / "evals" / "lat-eval"
    for sub in ("eval.json", "judge.py", "reference", "start", "shortcut"):
        src_item = eval_src / sub
        dst_item = eval_dir / sub
        if src_item.is_dir():
            (dst_item / "calculator.py").write_text(
                (src_item / "calculator.py").read_text(encoding="utf-8"), encoding="utf-8"
            )
        else:
            dst_item.write_text(src_item.read_text(encoding="utf-8"), encoding="utf-8")
    assert cli.main(["eval", "check", "lat-eval"]) == 0
    assert cli.main(["eval", "freeze", "lat-eval", "--yes"]) == 0

    buf_g = io.StringIO()
    with redirect_stdout(buf_g):
        assert cli.main(["--json", "goal", "new", "--title", "lat", "--template", "latency-tune", "--eval", "lat-eval"]) == 0
    goal_id = json.loads(buf_g.getvalue())["goal_id"]

    from mloop.llm.types import LLMResponse, StopReason
    from mloop.messages import ToolCallPart
    from mloop.types import TokenUsage

    def _write_resp(cid: str, val: str) -> LLMResponse:
        return LLMResponse(
            parts=(ToolCallPart(id=cid, name="write_file", arguments={"path": "latency.txt", "content": val}),),
            stop_reason=StopReason.TOOL_USE,
            usage=TokenUsage(input_tokens=10, output_tokens=5),
        )

    # Iter 0 writes 90.0 (> 50.0 -> keep, must NOT stop); Iter 1 writes 40.0 (<= 50.0 -> keep, stops via threshold!)
    # If threshold wrongly used >=, iter 0 (90.0 >= 50.0) would stop after 1 iteration instead of 2.
    responses = [
        _write_resp("c0", "90.0\n"),
        text_response("iter 0 done"),
        _write_resp("c1", "40.0\n"),
        text_response("iter 1 done"),
        text_response("unused"),
    ]
    monkeypatch.setattr(cli, "_build_model_client", lambda: FakeModelClient(responses=list(responses)))

    buf_r = io.StringIO()
    with redirect_stdout(buf_r):
        rc = cli.main(["--json", "run", "--goal", goal_id, "--variant", "v1"])
    assert rc == 0
    out = json.loads(buf_r.getvalue())
    assert out["iterations"] == 2, f"90ms must not trigger threshold stop when direction=down: {out}"
    assert out["best_score"] == 40.0
    assert [row["decision"] for row in out["ledger"]] == ["keep", "keep"]


