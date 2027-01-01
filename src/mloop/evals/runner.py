"""Local subprocess judge runner (TASK-9, ITEM-19; spec F3.4).

One subprocess per task, no shell (argv built directly, so judge paths cannot
inject), explicit timeout (default 600s) with the process killed on expiry.
Outcome mapping: timeout -> runtime_failure; judge crash / bad output /
out-of-bounds score -> evaluator_error; rubric/claims -> judge_pending until
an LLM judge lands (M2).
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

from mloop.evals.model import Criterion, Eval, Task, TrialOutcome

PENDING_SIGNAL_TYPES = ("rubric", "claims")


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

    def _judge_argv(self, task_file: Path) -> list[str]:
        # argv built directly from the declared command shape; never a shell string
        return [
            self._python,
            str(self._eval_root / "judge.py"),
            "--workspace",
            str(self._workspace),
            "--task",
            str(task_file),
        ]

    def _run_one(self, task_file: Path, task_id: str) -> TaskResult:
        started = time.monotonic()
        # Bytecode off in the judge sandbox: judge-run imports otherwise drop
        # fresh __pycache__ files into the scored workspace, and on Windows an
        # AV scanner holding those just-written files makes scratch cleanup
        # rmtree fail with WinError 145 (delete-pending race).
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        try:
            completed = subprocess.run(
                self._judge_argv(task_file),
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
        latency = int((time.monotonic() - started) * 1000)
        if completed.returncode != 0:
            return TaskResult(
                task_id=task_id,
                outcome=TrialOutcome.EVALUATOR_ERROR,
                detail=f"judge exit {completed.returncode}: {completed.stderr.strip()[:200]}",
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
        if not isinstance(score, (int, float)):
            return TaskResult(
                task_id=task_id,
                outcome=TrialOutcome.EVALUATOR_ERROR,
                detail="judge output has no numeric score",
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
