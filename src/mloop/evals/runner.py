"""Local subprocess judge runner (TASK-9, ITEM-19; spec F3.4).

One subprocess per task, no shell (argv built directly, so judge paths cannot
inject), explicit timeout (default 600s) with the process killed on expiry.
Outcome mapping: timeout -> runtime_failure; judge crash / bad output /
out-of-bounds score -> evaluator_error; rubric/claims -> judge_pending until
an LLM judge lands (M2).

AC-M5-2 sandbox feasible subset: the judge process runs with a purified
environment (whitelist, no *KEY*/*TOKEN*/*SECRET*/*CREDENTIALS*, no MLOOP_*),
against a per-task workspace snapshot (its writes never reach the original
workspace). Network isolation is stdlib-infeasible - declared as a known
boundary in docs/judge-adopt-policy.md.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path

from mloop.evals.model import Criterion, Eval, Task, TrialOutcome

PENDING_SIGNAL_TYPES = ("rubric", "claims")

# AC-M5-2 environment whitelist: system-essentials a stdlib judge subprocess
# needs to boot and run; everything else (secret-shaped keys, MLOOP_*, the
# rest of the host session) is stripped by omission. Prefix keep: PROCESSOR_*.
_SANDBOX_ENV_KEEP = frozenset({
    "COMSPEC", "HOME", "LANG", "LC_ALL", "NUMBER_OF_PROCESSORS", "OS",
    "PATH", "PATHEXT", "PYTHONUTF8", "SYSTEMDRIVE", "SYSTEMROOT", "TEMP",
    "TMP", "TMPDIR", "WINDIR",
})
_SANDBOX_ENV_KEEP_PREFIX = ("PROCESSOR_",)


def judge_sandbox_env(base: dict[str, str] | None = None) -> dict[str, str]:
    """Purified environment for the judge subprocess (AC-M5-2 B1).

    Whitelist, not strip-list: only system-essential keys survive, so newly
    invented secret-shaped variable names are stripped by default without
    maintaining a denylist. PYTHONDONTWRITEBYTECODE=1 is always forced
    (judge-run imports must not drop fresh __pycache__ into the scored
    workspace: on Windows an AV scanner holding those just-written files
    makes scratch cleanup rmtree fail with WinError 145, delete-pending).
    """
    source = os.environ if base is None else base
    kept = {
        key: value
        for key, value in source.items()
        if key in _SANDBOX_ENV_KEEP or key.startswith(_SANDBOX_ENV_KEEP_PREFIX)
    }
    kept["PYTHONDONTWRITEBYTECODE"] = "1"
    return kept


def _rmtree_snapshot(path: Path, attempts: int = 6, delay: float = 0.5) -> None:
    """Bounded-retry cleanup of a snapshot dir we created (Windows AV may hold
    judge-written files briefly). Exhausted retries leave the temp dir behind
    instead of crashing a run whose results are already computed."""
    for attempt in range(attempts):
        try:
            shutil.rmtree(path)
            return
        except OSError:
            if attempt == attempts - 1:
                print(
                    f"mloop: judge snapshot cleanup exhausted retries, "
                    f"temp dir left behind: {path}",
                    file=sys.stderr,
                )
                return
            time.sleep(delay)


@dataclass
class TaskResult:
    """Judge verdict for one task."""

    task_id: str
    outcome: str
    score: float | None = None
    detail: str = ""
    latency_ms: int = 0
    stdout: str = ""


@dataclass
class RunResult:
    """One scoring pass over the whole task set (one rep)."""

    eval_id: str
    variant: str
    rep: int
    results: list[TaskResult] = field(default_factory=list)
    run_digest: str = ""

    def aggregate_score(self, criterion: Criterion) -> float | None:
        scores = [r.score for r in self.results if r.outcome == TrialOutcome.SCORED and r.score is not None]
        if len(scores) != len(self.results) or not scores:
            return None
        return sum(scores) / len(scores)


def compute_run_digest(results: list[TaskResult]) -> str:
    """sha256 over sorted task ids + stdout bodies: result-file integrity anchor."""
    hasher = hashlib.sha256()
    for result in sorted(results, key=lambda r: r.task_id):
        hasher.update(result.task_id.encode("utf-8"))
        hasher.update(b"\x00")
        hasher.update(result.stdout.encode("utf-8"))
        hasher.update(b"\x00")
    return hasher.hexdigest()


class EvalRunner:
    """Runs the criterion judge over every task in a workspace."""

    def __init__(
        self,
        eval_obj: Eval,
        eval_root: Path,
        *,
        workspace: Path,
        python_executable: str | None = None,
        timeout_seconds: int | None = None,
    ) -> None:
        self._eval = eval_obj
        self._eval_root = Path(eval_root)
        self._workspace = Path(workspace)
        self._python = python_executable or sys.executable
        self._timeout = timeout_seconds or eval_obj.criterion.timeout_seconds

    def _judge_argv(self, task_file: Path, workspace: Path) -> list[str]:
        # argv built directly from the declared command shape; never a shell string
        return [
            self._python,
            str(self._eval_root / "judge.py"),
            "--workspace",
            str(workspace),
            "--task",
            str(task_file),
        ]

    def _run_one(self, task_file: Path, task_id: str) -> TaskResult:
        started = time.monotonic()
        env = judge_sandbox_env()
        # AC-M5-2 B2: the judge sees a per-task snapshot copy, so its writes
        # (hostile or buggy) never reach the original workspace; a fresh copy
        # per task also keeps every judge run on the pristine workspace.
        snapshot_root = Path(tempfile.mkdtemp(prefix="mloop-judge-snap-"))
        try:
            snapshot_ws = snapshot_root / "workspace"
            try:
                shutil.copytree(
                    self._workspace, snapshot_ws,
                    ignore=shutil.ignore_patterns("__pycache__"),
                )
            except OSError as error:
                # a locked workspace file (AV scanner) must not crash the run
                # above us — this task loses its score, mapped like judge fails
                return TaskResult(
                    task_id=task_id,
                    outcome=TrialOutcome.EVALUATOR_ERROR,
                    detail=f"workspace snapshot failed: {error}",
                    latency_ms=int((time.monotonic() - started) * 1000),
                )
            try:
                completed = subprocess.run(
                    self._judge_argv(task_file, snapshot_ws),
                    capture_output=True,
                    text=True,
                    timeout=self._timeout,
                    check=False,
                    cwd=str(self._eval_root),
                    env=env,
                )
            except subprocess.TimeoutExpired:
                return TaskResult(
                    task_id=task_id,
                    outcome=TrialOutcome.RUNTIME_FAILURE,
                    detail=f"judge timed out after {self._timeout}s",
                    latency_ms=int((time.monotonic() - started) * 1000),
                )
        finally:
            _rmtree_snapshot(snapshot_root)
        latency = int((time.monotonic() - started) * 1000)
        if completed.returncode != 0:
            # AC-M6-3 parse-first: the verdict JSON on stdout is the single
            # source of truth - a legal verdict keeps its semantics even when
            # the judge process exits non-zero (e.g. shell wrapper cleanup
            # failures). Anything _parse_output rejects folds back into the
            # exit-code detail while preserving both stderr and parser diagnostics.
            declared = self._parse_output(task_id, completed.stdout, latency)
            if declared.outcome != TrialOutcome.EVALUATOR_ERROR:
                return declared
            stderr_summary = completed.stderr.strip()[:200]
            head = f"judge exit {completed.returncode}"
            if stderr_summary:
                head = f"{head}: {stderr_summary}"
            detail = f"{head} ({declared.detail})" if declared.detail else head
            return TaskResult(
                task_id=task_id,
                outcome=TrialOutcome.EVALUATOR_ERROR,
                detail=detail,
                latency_ms=latency,
                stdout=completed.stdout,
            )
        return self._parse_output(task_id, completed.stdout, latency)

    def _parse_output(self, task_id: str, stdout: str, latency_ms: int) -> TaskResult:
        declared = self._parse_declared(stdout)
        if declared is None:
            return TaskResult(
                task_id=task_id,
                outcome=TrialOutcome.EVALUATOR_ERROR,
                detail="judge stdout is not a valid score JSON",
                latency_ms=latency_ms,
                stdout=stdout,
            )
        outcome = declared.get("outcome")
        if outcome is not None and outcome not in (
            TrialOutcome.SCORED,
            TrialOutcome.RUNTIME_FAILURE,
            TrialOutcome.UNSCORED,
            TrialOutcome.EVALUATOR_ERROR,
        ):
            return TaskResult(
                task_id=task_id,
                outcome=TrialOutcome.EVALUATOR_ERROR,
                detail=f"unknown judge outcome: {outcome!r}",
                latency_ms=latency_ms,
                stdout=stdout,
            )
        if outcome == TrialOutcome.EVALUATOR_ERROR:
            return TaskResult(
                task_id=task_id,
                outcome=TrialOutcome.EVALUATOR_ERROR,
                detail=str(declared.get("reason") or declared.get("detail") or "judge declared evaluator_error"),
                latency_ms=latency_ms,
                stdout=stdout,
            )
        if outcome == TrialOutcome.RUNTIME_FAILURE:
            return TaskResult(
                task_id=task_id,
                outcome=TrialOutcome.RUNTIME_FAILURE,
                detail=str(declared.get("reason", "")),
                latency_ms=latency_ms,
                stdout=stdout,
            )
        if outcome == TrialOutcome.UNSCORED:
            return TaskResult(
                task_id=task_id,
                outcome=TrialOutcome.UNSCORED,
                detail=str(declared.get("reason", "")),
                latency_ms=latency_ms,
                stdout=stdout,
            )
        score = declared.get("score")
        if isinstance(score, bool) or not isinstance(score, (int, float)) or not math.isfinite(float(score)):
            return TaskResult(
                task_id=task_id,
                outcome=TrialOutcome.EVALUATOR_ERROR,
                detail="judge output has no finite numeric score",
                latency_ms=latency_ms,
                stdout=stdout,
            )
        score_f = float(score)
        criterion = self._eval.criterion
        if not (criterion.min_score <= score_f <= criterion.pass_score):
            return TaskResult(
                task_id=task_id,
                outcome=TrialOutcome.EVALUATOR_ERROR,
                detail=f"score {score_f} outside criterion bounds "
                f"[{criterion.min_score}, {criterion.pass_score}] (possible implant)",
                latency_ms=latency_ms,
                stdout=stdout,
            )
        return TaskResult(
            task_id=task_id,
            outcome=TrialOutcome.SCORED,
            score=score_f,
            latency_ms=latency_ms,
            stdout=stdout,
        )

    def _parse_declared(self, stdout: str) -> dict | None:
        for line in reversed(stdout.strip().splitlines()):
            line = line.strip()
            if not line:
                continue
            try:
                data = json.loads(line)
            except json.JSONDecodeError:
                continue
            return data if isinstance(data, dict) else None
        return None

    def run_tasks(self, tasks: list[Task], *, variant: str, rep: int = 0) -> RunResult:
        result = RunResult(eval_id=self._eval.eval_id, variant=variant, rep=rep)
        if self._eval.signal_type in PENDING_SIGNAL_TYPES:
            for task in tasks:
                result.results.append(
                    TaskResult(
                        task_id=task.task_id,
                        outcome=TrialOutcome.JUDGE_PENDING,
                        detail="LLM-judge signal type; scoring lands in M2",
                    )
                )
            result.run_digest = compute_run_digest(result.results)
            return result
        for task in tasks:
            task_file = self._eval_root / "tasks" / f"{task.task_id}.json"
            result.results.append(self._run_one(task_file, task.task_id))
        result.run_digest = compute_run_digest(result.results)
        return result
