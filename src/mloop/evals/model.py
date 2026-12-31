"""Eval data model and on-disk layout (TASK-8, ITEM-16; spec 5.2 evals row).

Layout under ``<repo>/.mloop/evals/<eval_id>/``::

    eval.json        declaration (eval_id / signal_type / criterion / shortcut)
    tasks/<id>.json  one file per task (task_count >= 5)
    judge.py         judge command entry (scored via subprocess runner)
    reference/       overlay that must score full marks (validity check 1)
    start/           overlay that must score minimum (validity check 2)
    shortcut/        overlay that must NOT score full (anti-gaming preview)
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from mloop.errors import MLoopError

EVAL_ID_PATTERN = re.compile(r"^[a-z0-9-]{3,40}$")
TASK_ID_PATTERN = re.compile(r"^[a-z0-9-]{3,40}$")
SIGNAL_TYPES = ("tests", "metric", "scalar", "rubric", "claims")
VALIDITIES = ("draft", "valid", "frozen", "invalid")

EVAL_FILE = "eval.json"
TASKS_DIR = "tasks"
JUDGE_FILE = "judge.py"
REFERENCE_DIR = "reference"
START_DIR = "start"
SHORTCUT_DIR = "shortcut"

DEFAULT_TASK_COUNT_MIN = 5


class EvalValidationError(MLoopError):
    """Eval declaration violates the 6.1 rules."""


class EvalStateError(MLoopError):
    """Operation not allowed in the eval's current validity state."""


class TrialOutcome:
    """Trial five states - mutually exclusive, never merged (spec F3.5)."""

    SCORED = "scored"
    JUDGE_PENDING = "judge_pending"
    EVALUATOR_ERROR = "evaluator_error"
    RUNTIME_FAILURE = "runtime_failure"
    UNSCORED = "unscored"

    ALL = (SCORED, JUDGE_PENDING, EVALUATOR_ERROR, RUNTIME_FAILURE, UNSCORED)


@dataclass
class TrialRecord:
    """One scored task run (spec 5.2 trials row plus guard provenance fields)."""

    trial_id: str
    eval_id: str
    variant: str
    task_id: str
    rep: int
    outcome: str
    score: float | None = None
    latency_ms: int = 0
    tokens_in: int = 0
    tokens_out: int = 0
    superseded: int = 0
    evidence_digest: str | None = None
    settlement_id: str | None = None
    created_at: int = 0

    def __post_init__(self) -> None:
        if self.outcome not in TrialOutcome.ALL:
            raise EvalValidationError(f"trial outcome {self.outcome!r} not in {TrialOutcome.ALL}")
        if self.outcome == TrialOutcome.SCORED:
            if self.score is None:
                raise EvalValidationError("scored trial requires a score")
            if self.score < 0.0:
                raise EvalValidationError("scored trial score must be >= 0")
        for name in ("latency_ms", "tokens_in", "tokens_out", "rep", "superseded"):
            if getattr(self, name) < 0:
                raise EvalValidationError(f"trial {name} must be >= 0")


@dataclass(frozen=True)
class Criterion:
    """How a task is scored: one judge command run per task."""

    command: str = "python judge.py --workspace {workspace} --task {task}"
    pass_score: float = 1.0
    min_score: float = 0.0
    timeout_seconds: int = 600

    def __post_init__(self) -> None:
        self.validate()

    def validate(self) -> None:
        if "{workspace}" not in self.command or "{task}" not in self.command:
            raise EvalValidationError("criterion.command must contain {workspace} and {task}")
        if not (0.0 <= self.min_score < self.pass_score):
            raise EvalValidationError("criterion bounds require 0 <= min_score < pass_score")
        if self.timeout_seconds <= 0:
            raise EvalValidationError("criterion.timeout_seconds must be positive")


@dataclass(frozen=True)
class Task:
    """One eval task: identity plus judge inputs."""

    task_id: str
    title: str = ""
    function: str = ""
    cases: list[dict] = field(default_factory=list)
    extra: dict = field(default_factory=dict)


@dataclass
class Eval:
    """Aggregate root for the eval gate (spec 5.2 field names)."""

    eval_id: str
    signal_type: str
    task_count: int
    criterion: Criterion = field(default_factory=Criterion)
    shortcut_overlay: str = SHORTCUT_DIR
    validity: str = "draft"
    freeze_digest: str | None = None
    frozen_at: int | None = None
    repair_reason: str | None = None

    def __post_init__(self) -> None:
        self.validate()

    def validate(self) -> None:
        if not EVAL_ID_PATTERN.match(self.eval_id):
            raise EvalValidationError(
                f"eval_id {self.eval_id!r} must match ^[a-z0-9-]{{3,40}}$"
            )
        if self.task_count < DEFAULT_TASK_COUNT_MIN:
            raise EvalValidationError(
                f"task_count {self.task_count} is below the minimum of {DEFAULT_TASK_COUNT_MIN}"
            )
        if self.signal_type not in SIGNAL_TYPES:
            raise EvalValidationError(
                f"signal_type {self.signal_type!r} not in {SIGNAL_TYPES}"
            )
        if self.validity not in VALIDITIES:
            raise EvalValidationError(f"validity {self.validity!r} not in {VALIDITIES}")
        self.criterion.validate()

    def save(self, eval_root: Path) -> None:
        eval_root.mkdir(parents=True, exist_ok=True)
        payload = {
            "eval_id": self.eval_id,
            "signal_type": self.signal_type,
            "criterion": {
                "command": self.criterion.command,
                "pass_score": self.criterion.pass_score,
                "min_score": self.criterion.min_score,
                "timeout_seconds": self.criterion.timeout_seconds,
            },
            "shortcut_overlay": self.shortcut_overlay,
            "validity": self.validity,
            "freeze_digest": self.freeze_digest,
            "frozen_at": self.frozen_at,
            "repair_reason": self.repair_reason,
        }
        (eval_root / EVAL_FILE).write_text(
            json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
        )


def load_task(task_file: Path) -> Task:
    data = json.loads(task_file.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise EvalValidationError(f"task file {task_file.name} is not a JSON object")
    task_id = str(data.get("task_id") or task_file.stem)
    # R-A finding 4 (M2 first fix): task_id feeds judge argv and the evidence
    # write path - an unsanitized id from an adopted third-party eval package
    # could traverse out of .mloop. Same slug whitelist as eval_id.
    if not TASK_ID_PATTERN.match(task_id):
        raise EvalValidationError(
            f"task_id {task_id!r} must match ^[a-z0-9-]{{3,40}}$"
        )
    return Task(
        task_id=str(task_id),
        title=str(data.get("title", "")),
        function=str(data.get("function", "")),
        cases=list(data.get("cases", [])),
        extra={k: v for k, v in data.items() if k not in {"task_id", "title", "function", "cases"}},
    )


def load_tasks(eval_root: Path) -> list[Task]:
    tasks_dir = eval_root / TASKS_DIR
    if not tasks_dir.is_dir():
        raise EvalValidationError(f"missing tasks directory under {eval_root}")
    files = sorted(tasks_dir.glob("*.json"))
    if not files:
        raise EvalValidationError(f"no task files under {tasks_dir}")
    return [load_task(path) for path in files]


def load_eval(eval_root: Path) -> Eval:
    """Read eval.json + count tasks; validates the 6.1 rules."""
    eval_file = eval_root / EVAL_FILE
    if not eval_file.is_file():
        raise EvalValidationError(f"missing {EVAL_FILE} under {eval_root}")
    data = json.loads(eval_file.read_text(encoding="utf-8"))
    criterion_data = data.get("criterion") or {}
    eval_obj = Eval(
        eval_id=str(data.get("eval_id", eval_root.name)),
        signal_type=str(data.get("signal_type", "tests")),
        task_count=len(list((eval_root / TASKS_DIR).glob("*.json"))) if (eval_root / TASKS_DIR).is_dir() else 0,
        criterion=Criterion(
            command=str(criterion_data.get("command", Criterion.command)),
            pass_score=float(criterion_data.get("pass_score", 1.0)),
            min_score=float(criterion_data.get("min_score", 0.0)),
            timeout_seconds=int(criterion_data.get("timeout_seconds", 600)),
        ),
        shortcut_overlay=str(data.get("shortcut_overlay", SHORTCUT_DIR)),
        validity=str(data.get("validity", "draft")),
        freeze_digest=data.get("freeze_digest"),
        frozen_at=data.get("frozen_at"),
        repair_reason=data.get("repair_reason"),
    )
    return eval_obj
