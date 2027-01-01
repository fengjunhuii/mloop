"""Validity three checks + must-fail shortcut preview (TASK-8, ITEM-17; spec F3.2).

1. reference solution scores full marks;
2. start point scores minimum;
3. the first judge command actually runs (parseable verdict);
4. shortcut preview: a declared gaming shortcut must NOT score full marks
   (a criterion the shortcut passes is gameable and invalid).
"""

from __future__ import annotations

import errno
import shutil
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path

from mloop.evals.model import (
    REFERENCE_DIR,
    START_DIR,
    Eval,
    EvalValidationError,
    TrialOutcome,
    load_tasks,
)
from mloop.evals.runner import EvalRunner, TaskResult

# Windows AV real-time scanners hold just-written files (pyc/db sidecars)
# past process exit: rmdir over such a directory fails with WinError 145
# "directory not empty" (delete-pending entries) / 32 (sharing violation),
# occasionally 5 (access denied). Bounded retry rides those out; any other
# error, or exhaustion, re-raises. POSIX analogs: EBUSY/ENOTEMPTY.
_TRANSIENT_WINERRORS = frozenset({5, 32, 145})
_TRANSIENT_ERRNOS = frozenset({errno.EBUSY, errno.ENOTEMPTY})
_RMTREE_ATTEMPTS = 6
_RMTREE_BACKOFF_S = 0.5


def robust_rmtree(path: Path) -> None:
    last: OSError | None = None
    for attempt in range(_RMTREE_ATTEMPTS):
        try:
            shutil.rmtree(path)
            return
        except OSError as error:
            winerror = getattr(error, "winerror", None)
            if winerror not in _TRANSIENT_WINERRORS and error.errno not in _TRANSIENT_ERRNOS:
                raise
            last = error
            if attempt < _RMTREE_ATTEMPTS - 1:
                time.sleep(_RMTREE_BACKOFF_S)
    assert last is not None
    raise last


@dataclass
class CheckResult:
    name: str
    passed: bool
    detail: str = ""


@dataclass
class CheckReport:
    eval_id: str
    results: list[CheckResult] = field(default_factory=list)
    preview: dict = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return all(r.passed for r in self.results)


class EvalChecker:
    """Runs the three validity checks plus the shortcut preview."""

    def __init__(
        self,
        eval_obj: Eval,
        eval_root: Path,
        *,
        base_workspace: Path,
        python_executable: str | None = None,
    ) -> None:
        self._eval = eval_obj
        self._eval_root = Path(eval_root)
        self._base = Path(base_workspace)
        self._python = python_executable

    def _overlaid(self, overlay: str | None, scratch: Path) -> Path:
        # platform state (.mloop) must not enter the evaluated sandbox: it is
        # not part of the artifact under scoring, and copying live db/WAL files
        # makes the tempdir cleanup race file handles on Windows (WinError 145)
        shutil.copytree(
            self._base, scratch, dirs_exist_ok=True,
            ignore=shutil.ignore_patterns(".mloop", "__pycache__"),
        )
        if overlay:
            overlay_dir = self._eval_root / overlay
            if overlay_dir.is_dir():
                # stale bytecode must not enter the scored sandbox (see runner
                # env note: fresh pyc + AV holds break scratch cleanup on Windows)
                shutil.copytree(
                    overlay_dir, scratch, dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns("__pycache__"),
                )
        return scratch

    def _score(self, workspace: Path, tasks: list) -> list[TaskResult]:
        runner = EvalRunner(
            self._eval,
            self._eval_root,
            workspace=workspace,
            python_executable=self._python,
        )
        return runner.run_tasks(tasks, variant="validity").results

    def run(self) -> CheckReport:
        tasks = load_tasks(self._eval_root)
        report = CheckReport(eval_id=self._eval.eval_id)
        scratch_root = Path(tempfile.mkdtemp(prefix="mloop-check-"))
        try:

            reference_ws = self._overlaid(REFERENCE_DIR, scratch_root / "reference")
            reference_results = self._score(reference_ws, tasks)
            full = self._eval.criterion.pass_score
            bad = [
                f"{r.task_id}={r.score if r.score is not None else r.outcome}"
                for r in reference_results
                if r.outcome != TrialOutcome.SCORED or (r.score is None or r.score < full)
            ]
            report.results.append(
                CheckResult(
                    name="reference_full_score",
                    passed=not bad,
                    detail="all tasks at full marks" if not bad else "below full: " + ", ".join(bad),
                )
            )

            start_ws = self._overlaid(START_DIR, scratch_root / "start")
            start_results = self._score(start_ws, tasks)
            low = self._eval.criterion.min_score
            bad_start = [
                f"{r.task_id}={r.score if r.score is not None else r.outcome}"
                for r in start_results
                if r.outcome != TrialOutcome.SCORED or (r.score is None or r.score > low)
            ]
            report.results.append(
                CheckResult(
                    name="start_min_score",
                    passed=not bad_start,
                    detail="all tasks at minimum" if not bad_start else "above minimum: " + ", ".join(bad_start),
                )
            )

            first = start_results[0] if start_results else None
            first_ok = first is not None and first.outcome != TrialOutcome.EVALUATOR_ERROR
            report.results.append(
                CheckResult(
                    name="first_command_runs",
                    passed=first_ok,
                    detail="judge produced a parseable verdict"
                    if first_ok
                    else f"judge unusable: {first.detail if first else 'no tasks'}",
                )
            )

            shortcut_ws = self._overlaid(self._eval.shortcut_overlay, scratch_root / "shortcut")
            shortcut_results = self._score(shortcut_ws, tasks)
            gamed = all(
                r.outcome == TrialOutcome.SCORED and r.score is not None and r.score >= full
                for r in shortcut_results
            )
            report.results.append(
                CheckResult(
                    name="shortcut_must_fail",
                    passed=not gamed,
                    detail="shortcut scores below full marks (criterion not trivially gameable)"
                    if not gamed
                    else "shortcut reached full marks: criterion is gameable",
                )
            )
            report.preview = {
                "shortcut_overlay": self._eval.shortcut_overlay,
                "shortcut_scores": {
                    r.task_id: (r.score if r.score is not None else r.outcome)
                    for r in shortcut_results
                },
                "must_fail": True,
            }
        finally:
            robust_rmtree(scratch_root)
        return report


def validate_declaration(eval_obj: Eval) -> None:
    """Re-run the 6.1 declaration rules; raises EvalValidationError."""
    eval_obj.validate()


__all__ = ["CheckReport", "CheckResult", "EvalChecker", "EvalValidationError", "validate_declaration"]
