"""TASK-8 B2-B3: validity three checks + must-fail shortcut preview."""

import errno
import shutil

import pytest

from helpers_evals import (
    BROKEN_SOLUTION,
    CHEAT_SOLUTION,
    GOOD_SOLUTION,
    JUDGE_SOURCE,
    make_eval_dir,
    make_workspace,
)
from mloop.evals import checks as checks_module
from mloop.evals.checks import EvalChecker, robust_rmtree
from mloop.evals.model import load_eval


def _checker(tmp_path, **kwargs):
    eval_root = make_eval_dir(tmp_path, **kwargs)
    eval_obj = load_eval(eval_root)
    return EvalChecker(eval_obj, eval_root, base_workspace=make_workspace(tmp_path)), eval_root


def test_b2_all_checks_pass_on_sound_eval(tmp_path) -> None:
    checker, _ = _checker(tmp_path)
    report = checker.run()
    assert report.ok is True
    assert [r.name for r in report.results] == [
        "reference_full_score",
        "start_min_score",
        "first_command_runs",
        "shortcut_must_fail",
    ]
    assert report.preview["must_fail"] is True
    # the cheat solution must be strictly below full marks on some task
    assert any(score != 1.0 for score in report.preview["shortcut_scores"].values())


def test_b2_reference_below_full_fails(tmp_path) -> None:
    # reference overlay is the broken solution: must score full but scores zero
    checker, _ = _checker(tmp_path, reference=BROKEN_SOLUTION)
    report = checker.run()
    ref = next(r for r in report.results if r.name == "reference_full_score")
    assert ref.passed is False
    assert "below full" in ref.detail
    assert report.ok is False


def test_b2_start_above_minimum_fails(tmp_path) -> None:
    # start overlay is already the good solution: must score minimum but scores full
    checker, _ = _checker(tmp_path, start=GOOD_SOLUTION)
    report = checker.run()
    start = next(r for r in report.results if r.name == "start_min_score")
    assert start.passed is False
    assert "above minimum" in start.detail


def test_b2_judge_unusable_fails_first_command(tmp_path) -> None:
    broken_judge = "this is not python at all ]]"
    checker, _ = _checker(tmp_path, judge=broken_judge)
    report = checker.run()
    first = next(r for r in report.results if r.name == "first_command_runs")
    assert first.passed is False
    assert "judge unusable" in first.detail


def test_b2_gameable_criterion_fails_shortcut_check(tmp_path) -> None:
    # shortcut overlay equals the reference solution: a criterion it passes is gameable
    checker, _ = _checker(tmp_path, shortcut=GOOD_SOLUTION)
    report = checker.run()
    shortcut = next(r for r in report.results if r.name == "shortcut_must_fail")
    assert shortcut.passed is False
    assert "gameable" in shortcut.detail


def test_b3_preview_structure_contains_scores_and_flag(tmp_path) -> None:
    checker, _ = _checker(tmp_path, shortcut=CHEAT_SOLUTION)
    report = checker.run()
    assert set(report.preview) == {"shortcut_overlay", "shortcut_scores", "must_fail"}
    assert report.preview["shortcut_overlay"] == "shortcut"
    assert len(report.preview["shortcut_scores"]) == 5
    assert JUDGE_SOURCE in (checker._eval_root / "judge.py").read_text(encoding="utf-8")


def test_b2_checks_are_isolated_per_scratch_workspace(tmp_path) -> None:
    # running twice must not leak overlay state between scratch dirs
    checker, _ = _checker(tmp_path)
    first = checker.run()
    second = checker.run()
    assert first.ok is True and second.ok is True


# ------------------------------------------------- rw6: Windows AV flake family


def test_b2_overlay_pycache_never_enters_scratch(tmp_path) -> None:
    # a stale on-disk __pycache__ in an overlay dir must not be copied into the
    # scored sandbox (fresh pyc + AV holds break scratch cleanup on Windows)
    checker, eval_root = _checker(tmp_path)
    stale = eval_root / "shortcut" / "__pycache__"
    stale.mkdir()
    (stale / "stale.cpython-312.pyc").write_bytes(b"\x00" * 32)
    scratch = checker._overlaid("shortcut", tmp_path / "scratch")
    assert not (scratch / "__pycache__").exists()
    assert (scratch / "calculator.py").is_file()


def test_b2_check_leaves_no_scratch_residue(tmp_path) -> None:
    checker, _ = _checker(tmp_path)
    report = checker.run()
    assert report.ok is True
    residues = list(tmp_path.glob("mloop-check-*"))
    assert residues == []


def test_robust_rmtree_removes_nested_tree(tmp_path) -> None:
    tree = tmp_path / "tree"
    (tree / "__pycache__").mkdir(parents=True)
    (tree / "__pycache__" / "x.cpython-312.pyc").write_bytes(b"")
    (tree / "calculator.py").write_text("x = 1\n", encoding="utf-8")
    robust_rmtree(tree)
    assert not tree.exists()


def test_robust_rmtree_retries_errno_transient_then_succeeds(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(checks_module, "_RMTREE_BACKOFF_S", 0)
    tree = tmp_path / "tree"
    tree.mkdir()
    (tree / "f.py").write_text("x = 1\n", encoding="utf-8")
    real_rmtree = shutil.rmtree
    calls = {"n": 0}

    def flaky(path, *args, **kwargs):
        calls["n"] += 1
        if calls["n"] == 1:
            raise OSError(errno.ENOTEMPTY, "Directory not empty")
        return real_rmtree(path, *args, **kwargs)

    monkeypatch.setattr(checks_module.shutil, "rmtree", flaky)
    robust_rmtree(tree)
    assert calls["n"] == 2
    assert not tree.exists()


def test_robust_rmtree_retries_winerror_145_shape(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(checks_module, "_RMTREE_BACKOFF_S", 0)
    tree = tmp_path / "tree"
    tree.mkdir()
    (tree / "f.py").write_text("x = 1\n", encoding="utf-8")
    real_rmtree = shutil.rmtree
    calls = {"n": 0}

    def flaky(path, *args, **kwargs):
        calls["n"] += 1
        if calls["n"] == 1:
            error = OSError(errno.ENOTEMPTY, "Directory not empty")
            error.winerror = 145
            raise error
        return real_rmtree(path, *args, **kwargs)

    monkeypatch.setattr(checks_module.shutil, "rmtree", flaky)
    robust_rmtree(tree)
    assert calls["n"] == 2
    assert not tree.exists()


def test_robust_rmtree_reraises_non_transient_immediately(tmp_path, monkeypatch) -> None:
    tree = tmp_path / "tree"
    tree.mkdir()
    calls = {"n": 0}

    def broken(path, *args, **kwargs):
        calls["n"] += 1
        raise OSError(errno.EROFS, "read-only file system")

    monkeypatch.setattr(checks_module.shutil, "rmtree", broken)
    with pytest.raises(OSError) as excinfo:
        robust_rmtree(tree)
    assert excinfo.value.errno == errno.EROFS
    assert calls["n"] == 1
