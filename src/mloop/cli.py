"""MLoop CLI: the full command surface (M1 TASK-12 + M2 control plane).

Exit codes: 0 = success, 1 = findings or warnings, 2 = usage or environment
errors. ``--json`` renders the same data objects the human output renders
(one source, two renderings). ``run`` refuses refusals with exit 2 (X5/X6/X10
gates); the model client is built from config, tests inject a fake via
``mloop.cli._build_model_client`` monkeypatching. M2 adds doctor / approve /
budget / halt / audit plus the state-machine-guarded goal lifecycle.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import time
import uuid
from pathlib import Path

from mloop.approvals import (
    ApprovalError,
    ApprovalPending,
    apply_approved,
    read_audit,
    request_approval,
    write_audit,
)
from mloop.approvals import (
    decide as decide_approval,
)
from mloop.assets import TemplateError, TemplateSpec, load_template

_DEFAULT_LOAD_TEMPLATE = load_template
from mloop.budget import IterationBudget, TerminationChecker, TerminationPolicy
from mloop.calibration import (
    append_calibration,
    calibration_summary,
    predict_iteration,
    read_calibration,
)
from mloop.config import RunDefaults, load_run_defaults
from mloop.dashboard import DEFAULT_PORT, BoardServer
from mloop.dashboard import serve_server as serve_board
from mloop.doctor import doctor_payload
from mloop.errors import ConfigError, ModelCallError
from mloop.evals.checks import EvalChecker
from mloop.evals.freeze import freeze, repair, require_usable
from mloop.evals.guard import (
    GuardViolation,
    assert_no_path_traversal,
    assert_write_allowed,
    digest_bytes,
    validate_trial_provenance,
)
from mloop.evals.model import (
    EVAL_ID_PATTERN,
    Eval,
    EvalStateError,
    EvalValidationError,
    TrialOutcome,
    TrialRecord,
    load_eval,
    load_tasks,
)
from mloop.evals.runner import EvalRunner
from mloop.evals.stats import compare_variants, report_to_json
from mloop.goals import (
    CRASH_CIRCUIT,
    UNSCORED_CIRCUIT,
    LeaseHeartbeat,
    TransitionError,
    circuit_breaker_tripped,
    count_trailing,
    lease_owner_pid,
    lease_owner_tag,
    lease_takeover_allowed,
    should_run,
    transition_goal,
)
from mloop.llm.config import LLMConfig
from mloop.loop import AgentLoop, FuseTrigger, LoopConfig
from mloop.messages import Message
from mloop.projection import best_from_ledger
from mloop.safety import (
    SafetyConfigError,
    SafetyPolicy,
    WriteBudget,
    enforce_write,
    load_safety,
)
from mloop.storage import StorageError, Store
from mloop.tools import ToolRegistry
from mloop.types import ToolEffect, ToolSpec, new_uuid_v7

EXIT_OK = 0
EXIT_FINDINGS = 1
EXIT_USAGE = 2

VALID_TERMINATIONS = ("budget", "patience", "threshold", "dry")
REPAIR_ATTEMPT_CAP = 3  # spec 5.4: repair-attempt ledger cap (F5.2, distinct from crash breaker)

MLOOP_TOML_TEMPLATE = """\
# MLoop defaults (spec 5.4). Goal-level flags may override these.
[budget]
rounds = 8
tokens = 200000

[termination]
patience = 3

[runner]
step_timeout_seconds = 600
crash_circuit = 3
unscored_circuit = 3
"""

SAFETY_YAML_TEMPLATE = """\
# MLoop hard denylist (F2.7). Path patterns, one per line. A hit refuses the
# write outright - it can never be approved past (X6a).
denylist: []
max_files: 200
"""

SIGNAL_CHOICES = ("tests", "metric", "scalar", "rubric", "claims")


class UsageError(Exception):
    """Exit-2 condition: bad usage or a refused environment state."""


# ---------------------------------------------------------------- workspace helpers


def find_mloop_dir(start: Path | None = None) -> Path:
    current = (start or Path.cwd()).resolve()
    candidate = current / ".mloop"
    if candidate.is_dir():
        return candidate
    raise UsageError(f"no .mloop/ directory at or above {current}; run 'mloop init' first")


def _resolve_in_workspace(workspace: Path, relative: str) -> Path:
    assert_no_path_traversal(relative)
    resolved = (workspace / relative).resolve()
    ws_resolved = workspace.resolve()
    if resolved != ws_resolved and ws_resolved not in resolved.parents:
        raise GuardViolation(f"tool target escapes the workspace: {relative}")
    return resolved


def _audit(mloop_dir: Path, entry: dict) -> None:
    write_audit(mloop_dir, entry)


def _run_defaults(mloop_dir: Path) -> RunDefaults:
    """AC-M4-9: workspace mloop.toml defaults; malformed file is exit-2 usage."""
    try:
        return load_run_defaults(mloop_dir)
    except ConfigError as error:
        raise UsageError(str(error)) from error


# ---------------------------------------------------------------- init


def _parse_budget(raw: str) -> tuple[int, int] | None:
    """Question ④ answer: ``rounds`` or ``rounds,tokens``; both positive ints."""
    parts = [p.strip() for p in raw.split(",")]
    if not 1 <= len(parts) <= 2:
        return None
    values: list[int] = []
    for part in parts:
        try:
            value = int(part)
        except ValueError:
            return None
        if value <= 0:
            return None
        values.append(value)
    return values[0], values[1] if len(values) == 2 else 200000


def _ask_four_questions() -> dict[str, str | int]:
    """AC-M5-1 TTY wizard (F-15): four questions, empty answer = recommended
    default so 一路回车 completes init. Prompts go to stderr so a ``--json``
    consumer's stdout stays payload-only. EOFError/KeyboardInterrupt propagate:
    cmd_init maps them to a cancel that has written nothing yet."""
    print("[1/4] ① 改进什么（artifact 绑定，如 calculator.py）[回车=未指定]", file=sys.stderr)
    artifact = input().strip() or "未指定"
    print("[2/4] ② 怎么算变好（信号类型: tests/metric/scalar/rubric/claims）[回车=tests]", file=sys.stderr)
    signal = ""
    while not signal:
        raw = input().strip()
        if not raw:
            signal = "tests"
        elif raw in SIGNAL_CHOICES:
            signal = raw
        else:
            print(f"  无效信号类型 {raw!r}；可选: {'/'.join(SIGNAL_CHOICES)}（回车=tests）", file=sys.stderr)
    print("[3/4] ③ 跑在哪：本地命令（MLoop 在本机当前目录直接执行；声明项，回车继续）", file=sys.stderr)
    input()
    print("[4/4] ④ 预算上限（轮数[,token 数]，如 8 或 12,300000）[回车=8,200000]", file=sys.stderr)
    rounds, tokens = 8, 200000
    while True:
        raw = input().strip()
        if not raw:
            break
        parsed = _parse_budget(raw)
        if parsed is None:
            print("  格式：轮数[,token 数]，两值均须为正整数，如 8 或 12,300000", file=sys.stderr)
            continue
        rounds, tokens = parsed
        break
    return {"artifact": artifact, "signal": signal, "budget_rounds": rounds, "budget_tokens": tokens}


def _render_init_toml(answers: dict[str, str | int]) -> str:
    header = (
        "# init 四问（AC-M5-1 TTY 引导；答案留档，预算键为实际消费键）:\n"
        f"# ① 改进什么 artifact: {answers['artifact']}\n"
        f"# ② 怎么算变好 signal: {answers['signal']}\n"
        "# ③ 跑在哪: 本地命令（MLoop 在本机当前目录直接执行）\n"
    )
    # non-TTY init writes MLOOP_TOML_TEMPLATE verbatim (B2 zero drift), so the
    # budget values are substituted against the template's exact literal lines
    body = MLOOP_TOML_TEMPLATE.replace("rounds = 8", f"rounds = {answers['budget_rounds']}")
    body = body.replace("tokens = 200000", f"tokens = {answers['budget_tokens']}")
    return header + body


def cmd_init(args: argparse.Namespace) -> tuple[dict, int]:
    root = Path.cwd()
    mloop_dir = root / ".mloop"
    if mloop_dir.exists():
        raise UsageError(".mloop/ already exists; init refuses to overwrite")
    wizard = not getattr(args, "yes", False) and sys.stdin.isatty()
    answers: dict[str, str | int] | None = None
    if wizard:
        try:
            answers = _ask_four_questions()
        except (EOFError, KeyboardInterrupt) as error:
            # B4 选型: questions run before any file exists, so a cancel never
            # leaves a half skeleton (exit 2 = refused environment state)
            raise UsageError("init 已取消（Ctrl+C/EOF）：未写入任何文件") from error
    mloop_dir.mkdir()
    (mloop_dir / "ledgers").mkdir()
    (mloop_dir / "evals").mkdir()
    (mloop_dir / "runs").mkdir()
    (mloop_dir / "reports").mkdir()
    toml_text = MLOOP_TOML_TEMPLATE if answers is None else _render_init_toml(answers)
    (mloop_dir / "mloop.toml").write_text(toml_text, encoding="utf-8")
    (mloop_dir / "safety.yaml").write_text(SAFETY_YAML_TEMPLATE, encoding="utf-8")
    store = Store(mloop_dir / "mloop.db")
    store.close()
    rounds = answers["budget_rounds"] if answers else 8
    tokens = answers["budget_tokens"] if answers else 200000
    payload = {
        "initialized": True,
        "root": str(mloop_dir),
        "defaults": {"budget_rounds": rounds, "budget_tokens": tokens},
        "wizard": {
            "asked": answers is not None,
            "artifact": answers["artifact"] if answers else None,
            "signal": answers["signal"] if answers else None,
        },
    }
    return payload, EXIT_OK


# ---------------------------------------------------------------- eval


def _copy_eval_content(source: Path, eval_root: Path) -> int:
    """Copy tasks + judge + overlay dirs (not declarations) from source."""
    if not source.is_dir():
        raise UsageError(f"eval source dir not found: {source}")
    copied = 0
    tasks_src = source / "tasks"
    if not tasks_src.is_dir():
        raise UsageError(f"source has no tasks/ directory: {source}")
    (eval_root / "tasks").mkdir(parents=True, exist_ok=True)
    for task_file in sorted(tasks_src.glob("*.json")):
        shutil.copy2(task_file, eval_root / "tasks" / task_file.name)
        copied += 1
    judge_src = source / "judge.py"
    if not judge_src.is_file():
        raise UsageError(f"source has no judge.py: {source}")
    shutil.copy2(judge_src, eval_root / "judge.py")
    for overlay in ("reference", "start", "shortcut"):
        overlay_src = source / overlay
        if overlay_src.is_dir():
            # stale __pycache__ must not enter eval_root: freeze() digests the
            # whole tree (rglob), so machine-local bytecode would make freeze
            # digests non-reproducible, and scored scratch copies inherit it
            shutil.copytree(
                overlay_src, eval_root / overlay, dirs_exist_ok=True,
                ignore=shutil.ignore_patterns("__pycache__"),
            )
    return copied


def _declared_eval(eval_root: Path) -> Eval:
    return load_eval(eval_root)


def _eval_id_or_fail(eval_id: str) -> str:
    """Slug-check an eval id against the Eval constructor's own pattern
    before it ever becomes a path segment (AC-M4-6: the eval commands join
    ``.mloop/evals/<id>`` directly, so the check must precede the join)."""
    if not EVAL_ID_PATTERN.match(eval_id):
        raise UsageError(f"eval id {eval_id!r} must match ^[a-z0-9-]{{3,40}}$")
    return eval_id


def cmd_eval_new(args: argparse.Namespace) -> tuple[dict, int]:
    mloop_dir = find_mloop_dir()
    _eval_id_or_fail(args.eval_id)  # before any copy: an invalid id leaves zero residue
    eval_root = mloop_dir / "evals" / args.eval_id
    if eval_root.exists():
        raise UsageError(f"eval {args.eval_id} already exists")
    copied = _copy_eval_content(Path(args.tasks_dir), eval_root)
    eval_obj = Eval(eval_id=args.eval_id, signal_type=args.signal, task_count=copied)
    eval_obj.save(eval_root)
    payload = {"eval_id": args.eval_id, "task_count": copied, "validity": eval_obj.validity, "adopted": bool(args.adopt)}
    return payload, EXIT_OK


def cmd_eval_check(args: argparse.Namespace) -> tuple[dict, int]:
    mloop_dir = find_mloop_dir()
    _eval_id_or_fail(args.eval_id)
    eval_root = mloop_dir / "evals" / args.eval_id
    eval_obj = _declared_eval(eval_root)
    try:
        require_usable(eval_obj, eval_root)  # frozen+changed -> invalid (X5)
    except EvalStateError as error:
        return {"eval_id": eval_obj.eval_id, "validity": eval_obj.validity, "error": str(error), "checks": []}, EXIT_FINDINGS
    checker = EvalChecker(eval_obj, eval_root, base_workspace=Path.cwd())
    report = checker.run()
    if not report.ok:
        payload = {"eval_id": eval_obj.eval_id, "validity": eval_obj.validity, "checks": [r.__dict__ for r in report.results], "preview": report.preview}
        return payload, EXIT_FINDINGS
    # GAP-1 (M2 first fix): a frozen eval has no frozen->valid edge in
    # the spec 4.2 state machine - a clean check keeps it frozen, so
    # the tamper digest stays armed for later X5 detection.
    if eval_obj.validity == "draft":
        eval_obj.validity = "valid"
        eval_obj.save(eval_root)
        # Store opened only at the write instant: holding the db open across
        # the judge subprocess storm leaves freshly written db/sidecar files
        # in an AV scan queue on Windows, and the next Store open then fails
        # with CANTOPEN past any sane retry window (flaky-ledger family 6).
        store = Store(mloop_dir / "mloop.db")
        try:
            store.upsert_eval(eval_obj.eval_id, eval_obj.signal_type, eval_obj.task_count, validity="valid")
        finally:
            store.close()
    payload = {"eval_id": eval_obj.eval_id, "validity": eval_obj.validity, "checks": [r.__dict__ for r in report.results], "preview": report.preview}
    return payload, EXIT_OK


def cmd_eval_freeze(args: argparse.Namespace) -> tuple[dict, int]:
    mloop_dir = find_mloop_dir()
    _eval_id_or_fail(args.eval_id)
    eval_root = mloop_dir / "evals" / args.eval_id
    eval_obj = _declared_eval(eval_root)
    if eval_obj.validity != "valid":
        raise UsageError(f"eval {args.eval_id} is {eval_obj.validity!r}; freeze needs valid (run 'mloop eval check')")
    if not args.yes and sys.stdin is not None and sys.stdin.isatty():
        answer = input(f"freeze eval {args.eval_id}? This records a tamper digest [y/N]: ")
        if answer.strip().lower() not in {"y", "yes"}:
            raise UsageError("freeze aborted by user")
    elif not args.yes and not (sys.stdin is not None and sys.stdin.isatty()):
        raise UsageError("freeze needs --yes in non-interactive sessions (double-confirm policy)")
    frozen = freeze(eval_obj, eval_root)
    store = Store(mloop_dir / "mloop.db")
    try:
        store.upsert_eval(
            frozen.eval_id, frozen.signal_type, frozen.task_count,
            validity="frozen", freeze_digest=frozen.freeze_digest, frozen_at=frozen.frozen_at,
        )
    finally:
        store.close()
    # AC-M4-4 (AC-G-3 clearance): freezing records a tamper digest - the
    # audit trail gets the same fact (digest is the auditable identifier)
    _audit(mloop_dir, {
        "action": "eval_freeze",
        "eval_id": frozen.eval_id,
        "freeze_digest": frozen.freeze_digest,
    })
    payload = {"eval_id": frozen.eval_id, "validity": "frozen", "freeze_digest": frozen.freeze_digest}
    return payload, EXIT_OK


def cmd_eval_repair(args: argparse.Namespace) -> tuple[dict, int]:
    mloop_dir = find_mloop_dir()
    _eval_id_or_fail(args.eval_id)
    eval_root = mloop_dir / "evals" / args.eval_id
    eval_obj = _declared_eval(eval_root)
    prior_repairs = [
        row for row in read_audit(mloop_dir)
        if row.get("action") == "eval_repair" and row.get("eval_id") == args.eval_id
    ]
    if len(prior_repairs) >= REPAIR_ATTEMPT_CAP:
        raise UsageError(
            f"eval {args.eval_id} already used {len(prior_repairs)} repair attempts "
            f"(cap {REPAIR_ATTEMPT_CAP}, F5.2 ledger); escalate to a human instead"
        )
    repaired = repair(eval_obj, eval_root, args.reason)
    store = Store(mloop_dir / "mloop.db")
    try:
        store.upsert_eval(
            repaired.eval_id, repaired.signal_type, repaired.task_count,
            validity="valid", repair_reason=repaired.repair_reason, freeze_digest=None, frozen_at=None,
        )
    finally:
        store.close()
    _audit(mloop_dir, {"action": "eval_repair", "eval_id": args.eval_id, "reason_len": len(args.reason)})
    payload = {"eval_id": repaired.eval_id, "validity": "valid", "repair_reason": repaired.repair_reason}
    return payload, EXIT_OK


# ---------------------------------------------------------------- goal


def _load_workspace_template(template_id: str, mloop_dir: Path) -> TemplateSpec:
    if load_template is _DEFAULT_LOAD_TEMPLATE:
        return load_template(template_id, mloop_dir=mloop_dir)
    return load_template(template_id)


def cmd_goal_new(args: argparse.Namespace) -> tuple[dict, int]:
    mloop_dir = find_mloop_dir()
    store = Store(mloop_dir / "mloop.db")
    try:
        if args.eval_id:
            _eval_id_or_fail(args.eval_id)
            eval_root = mloop_dir / "evals" / args.eval_id
            if not eval_root.is_dir():
                raise UsageError(f"eval {args.eval_id} does not exist under .mloop/evals/")
        try:
            template = _load_workspace_template(args.template, mloop_dir)
        except TemplateError as error:
            raise UsageError(str(error)) from error
        # D-15: an unflagged goal seeds its budget from the template's declared
        # termination budget (daily-triage's 1 round takes effect here); an
        # explicit --budget-rounds always wins. AC-M4-9: the workspace
        # mloop.toml [budget] sits between the template and the spec 5.4
        # defaults (goal-level declaration beats the global default).
        defaults = _run_defaults(mloop_dir)
        budget_rounds = args.budget_rounds
        if budget_rounds is None:
            template_budget = template.termination.budget_rounds if template.termination else None
            if template_budget is None:
                template_budget = defaults.budget_rounds
            budget_rounds = template_budget if template_budget is not None else 8
        goal_id = new_uuid_v7()
        goal_row = {
            "goal_id": goal_id,
            "title": args.title,
            "template_id": args.template,
            "eval_id": args.eval_id,
            "budget_rounds": budget_rounds,
        }
        if defaults.budget_tokens is not None:
            goal_row["budget_tokens"] = defaults.budget_tokens
        store.insert_goal(goal_row)
        goal = store.get_goal(goal_id)
        assert goal is not None
        return {"goal_id": goal_id, "title": goal["title"], "eval_id": goal["eval_id"], "status": goal["status"]}, EXIT_OK
    finally:
        store.close()


def cmd_goal_list(args: argparse.Namespace) -> tuple[dict, int]:
    mloop_dir = find_mloop_dir()
    store = Store(mloop_dir / "mloop.db")
    try:
        goals = store.list_goals()
        return {"goals": goals}, EXIT_OK
    finally:
        store.close()


def _goal_or_fail(store: Store, goal_id: str) -> dict:
    goal = store.get_goal(goal_id)
    if goal is None:
        raise UsageError(f"unknown goal: {goal_id}")
    return goal


_TRANSITIONS = {
    "pause": ("running", "paused"),
    "resume": ("paused", "running"),
    "unblock": ("blocked", "running"),
    "archive": ("done", "archived"),
    "archive_from_blocked": ("blocked", "archived"),
}


def cmd_goal_lifecycle(args: argparse.Namespace) -> tuple[dict, int]:
    action = args.action
    mloop_dir = find_mloop_dir()
    store = Store(mloop_dir / "mloop.db")
    try:
        goal = _goal_or_fail(store, args.goal_id)
        if action == "pause":
            updated = transition_goal(store, args.goal_id, "paused", pause_reason="manual", current=goal)
        elif action == "resume" or action == "unblock":
            # spec 4.2: the draft->running edge carries the run precondition
            # (eval bound); a bare lifecycle command must not bypass it (F-03)
            if goal["status"] == "draft" and not goal["eval_id"]:
                raise UsageError(
                    "goal has no eval bound; draft->running needs a bound eval "
                    "(bind with 'mloop goal new --eval', then resume)"
                )
            updated = transition_goal(store, args.goal_id, "running", current=goal)
        elif action == "archive":
            updated = transition_goal(store, args.goal_id, "archived", current=goal)
        elif action == "done":
            # AC-M4-10 (spec 4.2): the human close-out edge report_only -> done.
            # A machine-settled goal is closed by the run itself, never here.
            if goal["status"] != "report_only":
                raise UsageError(
                    f"goal done closes report_only goals only; current status: {goal['status']}"
                )
            updated = transition_goal(store, args.goal_id, "done", current=goal)
        elif action == "delete":
            if not args.yes:
                raise UsageError("goal delete needs --yes (double-confirm policy)")
            with store._transaction():
                store._conn.execute("DELETE FROM todos WHERE goal_id=?", (args.goal_id,))
                store._conn.execute("DELETE FROM approvals WHERE goal_id=?", (args.goal_id,))
                store._conn.execute("DELETE FROM goals WHERE goal_id=?", (args.goal_id,))
            # AC-M4-4 (AC-G-3 clearance): the D-7 audited-action set had goal
            # delete as its one CLI gap - destructive removal is audited too
            _audit(mloop_dir, {"action": "goal_delete", "goal_id": args.goal_id})
            return {"goal_id": args.goal_id, "status": "deleted"}, EXIT_OK
        elif action == "lease":
            if not getattr(args, "force", False):
                raise UsageError(
                    "goal lease needs --force (takeover kills an existing lease; X10)"
                )
            store.force_lease(args.goal_id, owner=f"forced:{int(time.time())}", ttl_seconds=600)
            _audit(mloop_dir, {"action": "lease_force", "goal_id": args.goal_id, "acquired": True})
            return {"goal_id": args.goal_id, "lease_acquired": True, "forced": True}, EXIT_OK
        else:
            raise UsageError(f"unknown goal action: {action}")
        _audit(mloop_dir, {"action": f"goal_{action}", "goal_id": args.goal_id, "to": updated["status"]})
        return {"goal_id": args.goal_id, "status": updated["status"]}, EXIT_OK
    finally:
        store.close()


def cmd_goal_show(args: argparse.Namespace) -> tuple[dict, int]:
    mloop_dir = find_mloop_dir()
    store = Store(mloop_dir / "mloop.db")
    try:
        goal = _goal_or_fail(store, args.goal_id)
        goal["ledger"] = store.read_ledger(mloop_dir, args.goal_id)
        return goal, EXIT_OK
    finally:
        store.close()


# ---------------------------------------------------------------- run


def _build_model_client():
    """Real path: explicit live switch + provider config via MLOOP_LLM_CONFIG (D-6).

    AC-M4-11: the switch is deliberately not a default - real provider
    construction without it would let a stray env var put paid calls on the
    happy path. Tests inject fakes directly and never pass through here.
    """
    if os.environ.get("MLOOP_LIVE_MODEL") != "1":
        raise UsageError(
            "real model calls are gated (D-6): set MLOOP_LIVE_MODEL=1 and point "
            "MLOOP_LLM_CONFIG at a JSON file with {api, model, api_key?, base_url?} "
            "(keys never live in the repo)"
        )
    config_path = os.environ.get("MLOOP_LLM_CONFIG", "")
    if not config_path:
        raise UsageError(
            "no model configured: point MLOOP_LLM_CONFIG at a JSON file with "
            "{api, model, api_key?, base_url?} (keys never live in the repo)"
        )
    data = json.loads(Path(config_path).read_text(encoding="utf-8"))
    from mloop.llm.clients import ConfiguredHTTPClient

    return ConfiguredHTTPClient(LLMConfig(**data))


class FileJournal:
    """Records pre-iteration file states so revert can restore them."""

    def __init__(self) -> None:
        self._snapshots: dict[str, bytes | None] = {}

    def record(self, path: Path) -> None:
        key = str(path)
        if key not in self._snapshots:
            self._snapshots[key] = path.read_bytes() if path.is_file() else None

    def revert(self) -> list[str]:
        restored: list[str] = []
        for key, content in self._snapshots.items():
            path = Path(key)
            if content is None:
                if path.is_file():
                    path.unlink()
                    restored.append(key)
            else:
                path.write_bytes(content)
                restored.append(key)
        self._snapshots.clear()
        return restored

    def reset(self) -> None:
        """Keep adopts the current files as the baseline: later reverts must
        only undo writes made after the keep, never the kept change itself."""
        self._snapshots.clear()

    def changed(self) -> list[str]:
        return sorted(self._snapshots)


def _run_tool_registry(
    workspace: Path,
    eval_root: Path,
    journal: FileJournal,
    safety: SafetyPolicy,
    budget: WriteBudget,
    approval_ctx: tuple[Store, Path, str] | None,
) -> ToolRegistry:
    registry = ToolRegistry()
    # .mloop/ is platform-owned: ledger/evidence writes must go through the
    # guard-validated APIs, never through the agent's tools (G1: a forged keep
    # row or rewritten evidence file must be unwritable from the loop)
    protected = [eval_root, workspace / ".mloop"]

    @registry.tool(ToolSpec(
        name="read_file", description="read a file inside the workspace", effect=ToolEffect.READ_ONLY
    ))
    def read_file(arguments: dict) -> dict:
        target = _resolve_in_workspace(workspace, str(arguments["path"]))
        assert_write_allowed(target, protected)
        if not target.is_file():
            return {"exists": False, "content": None}
        return {"exists": True, "content": target.read_text(encoding="utf-8")}

    @registry.tool(ToolSpec(
        name="write_file", description="write a file inside the workspace", effect=ToolEffect.REPO_MUTATING
    ))
    def write_file(arguments: dict) -> dict:
        target = _resolve_in_workspace(workspace, str(arguments["path"]))
        assert_write_allowed(target, protected)
        rel = enforce_write(safety, str(arguments["path"]), budget)  # X6a hard gate, pre-approval
        if approval_ctx is not None:
            approval_store, approval_mloop_dir, approval_goal_id = approval_ctx
            row = request_approval(
                approval_store, approval_mloop_dir, approval_goal_id,
                "write_file", {"path": rel, "content": str(arguments["content"])},
            )
            raise ApprovalPending(
                f"write to {rel!r} queued for human approval ({row['approval_id']}); "
                "it applies at the next run's gate phase once approved (X6b)"
            )
        journal.record(target)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(str(arguments["content"]), encoding="utf-8")
        return {"written": str(arguments["path"]), "bytes": len(str(arguments["content"]))}

    return registry


def _metric_direction(goal: dict, mloop_dir: Path | None = None) -> str:
    """Keep-comparison direction from the bound template's metric signal (up default)."""
    try:
        template = (
            _load_workspace_template(goal["template_id"], mloop_dir)
            if mloop_dir is not None
            else load_template(goal["template_id"])
        )
    except TemplateError:
        return "up"
    for signal in template.signals:
        if signal.role == "metric":
            return signal.direction
    return "up"


def _resume_state(store: Store, mloop_dir: Path, goal: dict, eval_obj: Eval, variant: str, *, direction: str = "up") -> tuple[int, int, int, float | None, int | None, int]:
    """Breakpoint math for --resume (X7): iterations done, budget consumed,
    next ledger iter, best-so-far, trailing no-improvement count.

    ``direction`` must match the run loop's keep comparison (F-11): a down
    metric keeps the minimum, so resume has to seed best_score the same way
    or the first redo iteration flips keep/revert.
    """
    live_trials = [t for t in store.list_trials(eval_id=eval_obj.eval_id, variant=variant) if not t.superseded]
    done_iterations = (max(t.rep for t in live_trials) + 1) if live_trials else 0
    consumed_tokens = sum(t.tokens_in + t.tokens_out for t in live_trials)
    prior_ledger = store.read_ledger(mloop_dir, goal["goal_id"])
    next_iter = (prior_ledger[-1]["iter"] + 1) if prior_ledger else 0
    best_score: float | None = None
    best_iter: int | None = None
    for row in prior_ledger:
        if row["decision"] == "keep":
            try:
                score = float(row["signal_value"])
            except ValueError:
                continue
            if best_score is None:
                better = True
            elif direction == "up":
                better = score > best_score
            else:
                better = score < best_score
            if better:
                best_score = score
                best_iter = row.get("best_pointer", row["iter"])
    no_improvement = count_trailing(prior_ledger, ("revert", "unscored"))
    return done_iterations, consumed_tokens, next_iter, best_score, best_iter, no_improvement


def cmd_run(args: argparse.Namespace) -> tuple[dict, int]:
    mloop_dir = find_mloop_dir()
    # evidence_root arms the store-side anti-implant recheck (R-A finding 2,
    # M2 first fix): scored settlements must cite a runner-written evidence file
    store = Store(mloop_dir / "mloop.db", evidence_root=mloop_dir / "runs")
    # AC-M4-9: workspace mloop.toml [runner] thresholds (breaker limits, step
    # timeout); absent keys fall back to the spec 5.4 values at each use site
    defaults = _run_defaults(mloop_dir)
    lease_owner: str | None = None
    heartbeat: LeaseHeartbeat | None = None
    try:
        goal = _goal_or_fail(store, args.goal_id)
        # gate sequence (spec 4.1 step 4): kill -> lease -> eval binding -> quota -> approvals
        ok, reason = should_run(store, goal)
        if not ok:
            raise UsageError(f"run refused: {reason}")
        lease_owner = lease_owner_tag("run")
        if not store.acquire_lease(args.goal_id, owner=lease_owner, ttl_seconds=600):
            holder = store.get_goal(args.goal_id)
            assert holder is not None
            if args.resume and lease_takeover_allowed(holder["lease_owner"], holder["lease_until"], int(time.time())):
                # X7/F-02: the holder is provably gone (expired TTL or dead PID
                # tag) - resume takes over through a CAS and leaves a trail; a
                # live holder is never taken over silently
                if not store.takeover_lease(args.goal_id, holder["lease_owner"], lease_owner, ttl_seconds=600):
                    lease_owner = None
                    raise UsageError("lease conflict: takeover lost a race (X10)")
                _audit(mloop_dir, {
                    "action": "lease_force_resume",
                    "goal_id": args.goal_id,
                    "previous_owner": holder["lease_owner"],
                })
            elif args.resume:
                pid = lease_owner_pid(holder["lease_owner"])
                holder_note = f" (pid {pid})" if pid else ""
                lease_owner = None
                raise UsageError(
                    "lease conflict: goal is held by a live process"
                    f"{holder_note}; wait for the lease TTL or run "
                    f"'mloop goal lease {args.goal_id} --force' (X10)"
                )
            else:
                lease_owner = None
                raise UsageError("lease conflict: another runner owns this goal (X10)")
        # R-A finding 3 (M2 first fix): a legal long run outlives one lease
        # TTL (serial judges can run past 600s) - renew in the background and
        # stop claiming iterations the moment the lease is lost
        heartbeat = LeaseHeartbeat(mloop_dir / "mloop.db", args.goal_id, lease_owner, ttl_seconds=600)
        heartbeat.start()
        eval_root = mloop_dir / "evals" / goal["eval_id"]
        eval_obj = _declared_eval(eval_root)
        try:
            require_usable(eval_obj, eval_root)  # X5 gate before any keep
        except EvalStateError as error:
            raise UsageError(str(error)) from error

        workspace = Path.cwd()
        safety = load_safety(mloop_dir)
        journal = FileJournal()
        write_budget = WriteBudget(max_files=safety.max_files)
        approval_ctx: tuple[Store, Path, str] | None = None
        if getattr(args, "approval", "off") == "required":
            approval_ctx = (store, mloop_dir, args.goal_id)

        # D-15 (M3): the template's termination declaration is the default
        # source when no explicit CLI flag is passed (CLI flag > template > spec
        # 5.4 defaults). A dry template runs a validation pass by default.
        try:
            template = _load_workspace_template(goal["template_id"], mloop_dir)
        except TemplateError:
            template = None
        template_term = template.termination if template is not None else None
        termination = args.termination
        if termination is None:
            template_dry = template_term is not None and template_term.dry
            termination = "dry" if template_dry else "budget"
        patience = args.patience
        if patience is None:
            template_patience = template_term.patience if template_term is not None else None
            patience = template_patience if template_patience is not None else 3
        threshold = args.threshold
        if threshold is None and template_term is not None:
            threshold = template_term.threshold
        if termination == "dry":
            # dry is a validation pass (F-05): gates run, but it must not
            # apply approved writes, flip the goal lifecycle, or touch disk
            _audit(mloop_dir, {"action": "run_finished", "goal_id": args.goal_id, "outcome": "dry"})
            payload = {"goal_id": args.goal_id, "variant": args.variant, "iterations": 0, "outcome": "dry",
                       "approvals_applied": 0, "ledger": []}
            return payload, EXIT_OK

        applied = apply_approved(store, mloop_dir, args.goal_id, workspace, safety=safety, journal=journal)

        # draft -> running is the gated run-start edge (spec 4.2)
        if goal["status"] == "draft":
            transition_goal(store, args.goal_id, "running", current=goal)

        resume_from = 0
        direction = _metric_direction(goal, mloop_dir)  # F-11: resume best comparison shares this
        if args.resume:
            (resume_from, consumed_tokens, next_iter, best_score, best_iter, no_improvement) = _resume_state(
                store, mloop_dir, goal, eval_obj, args.variant, direction=direction
            )
            iteration = next_iter
            # F-01: a redo never reuses a rep - a kill inside the settlement
            # window leaves partial rows whose settlement ids must not collide
            # with the redo's; fresh reps keep trial rows, ledger, and evidence
            # in one consistent generation
            rep = store.max_trial_rep(eval_obj.eval_id, args.variant) + 1
        else:
            live_prior = [t for t in store.list_trials(eval_id=eval_obj.eval_id, variant=args.variant) if not t.superseded]
            if live_prior:
                raise UsageError(
                    "variant already has trials; rerun/resume is opt-in - pass --resume "
                    "to continue from the settlement breakpoint (X1/X2 supersede+rep+1)"
                )
            # spec 5.2: ledger iter is monotonic per GOAL, and one goal's
            # ledger accumulates across variants (compare flow) - a fresh
            # second-variant run continues the numbering instead of forking
            # it back to 0 (AC-M4-7 B2; storage now refuses non-increasing iters)
            prior_rows = store.read_ledger(mloop_dir, args.goal_id)
            iteration = (prior_rows[-1]["iter"] + 1) if prior_rows else 0
            # spec 136: a rerun row lands at rep+1 next to its superseded
            # predecessor - fresh runs share the resume rule so a superseded
            # cell (X2 rerun) never collides on UNIQUE(eval, variant, task, rep)
            rep = store.max_trial_rep(eval_obj.eval_id, args.variant) + 1
            best_score = None
            best_iter = None
            no_improvement = 0
            consumed_tokens = 0
            resume_from = 0

        tasks = load_tasks(eval_root)
        model_client = _build_model_client()
        registry = _run_tool_registry(workspace, eval_root, journal, safety, write_budget, approval_ctx)
        goal_budget = IterationBudget(
            rounds_total=goal["budget_rounds"],
            tokens_total=goal["budget_tokens"],
            rounds_used=resume_from,
            tokens_used=consumed_tokens,
        )
        checker = TerminationChecker(
            TerminationPolicy(patience=patience, threshold=threshold, direction=direction)
        )
        ledger_rows: list[dict] = []
        trial_digests: set[str] = store.trial_digests()
        summary_text = ""
        final_outcome = "completed"
        client_config = getattr(model_client, "config", None)
        model_name = str(getattr(client_config, "model", "mloop")) if client_config is not None else "mloop"

        while True:
            stop = checker.evaluate(
                tokens_exhausted=goal_budget.tokens_used >= goal_budget.tokens_total,
                no_improvement_rounds=no_improvement,
                best_score=best_score,
            )
            if stop.stop:
                if stop.reason == "budget":
                    final_outcome = "budget_exhausted"
                break
            if not goal_budget.consume_round():
                final_outcome = "budget_exhausted"
                break
            # X8/AC-M2-10: re-read the kill state before claiming each new
            # iteration; a halt must stop claiming within 5s
            fresh = store.get_goal(args.goal_id)
            assert fresh is not None
            if fresh["kill_flag"] or store.get_global_flag("kill_flag") == "1":
                if fresh["status"] == "running":
                    transition_goal(store, args.goal_id, "paused", pause_reason="kill_switch", current=fresh)
                _audit(mloop_dir, {"action": "kill_switch_stop", "goal_id": args.goal_id, "iter": iteration})
                final_outcome = "kill_switch"
                break
            if heartbeat is not None and heartbeat.lost:
                # X10: the lease was retaken or force-taken out from under us -
                # stop claiming new iterations, never write against a rival holder
                _audit(mloop_dir, {"action": "lease_lost", "goal_id": args.goal_id, "iter": iteration})
                final_outcome = "lease_lost"
                break
            todo_id = store.insert_todo(
                args.goal_id, "iterate", f"iteration {iteration} ({args.variant})", str(uuid.uuid4())
            )
            store.claim_todo(todo_id, lease_owner)
            _audit(mloop_dir, {"action": "iteration_claim", "goal_id": args.goal_id, "iter": iteration, "todo_id": todo_id})

            loop = AgentLoop(
                model=model_client,
                dispatcher=registry.dispatcher(),
                budget=IterationBudget(rounds_total=2),  # one work round + one wrap-up round
                config=LoopConfig(model_name=model_name),
            )
            try:
                turn = loop.run([Message.user(
                    f"Iteration {iteration}: improve the code in this repository. Changes are scored by the frozen eval."
                )])
            except ModelCallError:
                # X1: retries exhausted inside the loop - record the crash row,
                # undo the unscored writes, and surface the environment exit
                crash_predicted = predict_iteration(journal.changed())
                restored = journal.revert()
                crash_row = store.append_ledger(
                    mloop_dir, args.goal_id,
                    {"iter": iteration,
                     "change": f"model call failed after retries; reverted {len(restored)} file(s)",
                     "signal_value": "n/a", "decision": "crash", "evidence_ref": None,
                     "best_pointer": best_iter},
                )
                ledger_rows.append(crash_row)
                # AC-M3-5: crashes are recorded but never score (hit stays null)
                append_calibration(
                    mloop_dir, args.goal_id,
                    {"iter": iteration, "predicted": crash_predicted, "realized": "crash",
                     "signal_value": "n/a",
                     "prev_best": None if best_score is None else f"{best_score:.4f}"},
                )
                store.settle_todo(todo_id, f"crash:{args.goal_id}:{iteration}", done=False)
                breaker = circuit_breaker_tripped(
                    store.read_ledger(mloop_dir, args.goal_id),
                    crash_limit=defaults.crash_circuit if defaults.crash_circuit is not None else CRASH_CIRCUIT,
                    unscored_limit=defaults.unscored_circuit if defaults.unscored_circuit is not None else UNSCORED_CIRCUIT,
                )
                if breaker == "crash":  # X4: 3 consecutive crashes -> blocked
                    fresh = store.get_goal(args.goal_id)
                    assert fresh is not None
                    if fresh["status"] == "running":
                        transition_goal(store, args.goal_id, "blocked", current=fresh)
                    final_outcome = "circuit_breaker_crash"
                else:
                    final_outcome = "crash"
                break
            except FuseTrigger as fuse:
                # AC-M6-2: TOOL_ERROR_FUSE_LIMIT consecutive identical tool
                # errors - crash-family wrap-up (the batch already carried its
                # envelopes), then pause the goal for human attention.
                goal_budget.record_usage(fuse.usage)
                _audit(
                    mloop_dir,
                    {
                        "action": "tool_error_fuse",
                        "goal_id": args.goal_id,
                        "iter": iteration,
                        "tool": fuse.tool,
                        "error_type": fuse.error_type,
                        "consecutive": fuse.consecutive,
                    },
                )
                crash_predicted = predict_iteration(journal.changed())
                restored = journal.revert()
                crash_row = store.append_ledger(
                    mloop_dir, args.goal_id,
                    {"iter": iteration,
                     "change": f"tool error fuse: {fuse.consecutive} consecutive identical errors "
                     f"from {fuse.tool}; reverted {len(restored)} file(s)",
                     "signal_value": "n/a", "decision": "crash", "evidence_ref": None,
                     "best_pointer": best_iter},
                )
                ledger_rows.append(crash_row)
                # crashes are recorded but never score (hit stays null)
                append_calibration(
                    mloop_dir, args.goal_id,
                    {"iter": iteration, "predicted": crash_predicted, "realized": "crash",
                     "signal_value": "n/a",
                     "prev_best": None if best_score is None else f"{best_score:.4f}"},
                )
                store.settle_todo(todo_id, f"crash:{args.goal_id}:{iteration}", done=False)
                fresh = store.get_goal(args.goal_id)
                assert fresh is not None
                if fresh["status"] == "running":
                    transition_goal(store, args.goal_id, "paused", pause_reason="tool_error_fuse", current=fresh)
                final_outcome = "crash"
                break
            goal_budget.record_usage(turn.usage)
            # F4.4 (AC-M3-5): the reviewer's prediction comes from the work
            # round alone, strictly before any score is read - the temporal
            # order is what makes the hit-rate a calibration signal
            predicted = predict_iteration(journal.changed())

            # score the workspace as it stands after this iteration
            # AC-M4-9: a toml-declared step timeout is a deliberate workspace
            # knob and overrides the eval criterion's (itself defaulted to 600)
            runner = EvalRunner(
                eval_obj, eval_root, workspace=workspace,
                timeout_seconds=defaults.step_timeout_seconds,
            )
            run_result = runner.run_tasks(tasks, variant=args.variant, rep=rep)
            iter_digests: set[str] = set()
            runs_dir = mloop_dir / "runs" / args.goal_id / str(rep)
            runs_dir.mkdir(parents=True, exist_ok=True)
            for result in run_result.results:
                evidence = json.dumps(
                    {"task_id": result.task_id, "outcome": result.outcome, "score": result.score,
                     "detail": result.detail, "stdout": result.stdout[-2000:]},
                    ensure_ascii=False,
                ).encode("utf-8")
                (runs_dir / f"{result.task_id}.json").write_bytes(evidence)
                digest = digest_bytes(evidence)
                iter_digests.add(digest)
                trial = TrialRecord(
                    trial_id=str(new_uuid_v7()),
                    eval_id=eval_obj.eval_id,
                    variant=args.variant,
                    task_id=result.task_id,
                    rep=rep,
                    outcome=result.outcome,
                    score=result.score,
                    evidence_digest=digest,
                    settlement_id=f"{args.goal_id}:{args.variant}:{result.task_id}:{rep}",
                )
                # R-A finding 2 (M2 first fix): validate BEFORE registering the
                # trial's own digest into trial_digests - membership must be
                # grounded in the runner's evidence registration (iter_digests)
                # plus prior store digests, never in the trial vouching for
                # itself; the store recheck then re-verifies the file on disk.
                validate_trial_provenance(trial, eval_obj.criterion, trial_digests | iter_digests)
                trial_digests.add(digest)
                created_id, _created = store.record_trial_settlement(trial)
                store.settle_todo(todo_id, trial.settlement_id or created_id)

            scores = [r.score for r in run_result.results if r.outcome == TrialOutcome.SCORED and r.score is not None]
            aggregate = sum(scores) / len(scores) if scores and len(scores) == len(run_result.results) else None
            changed_files = journal.changed()
            change_text = f"wrote {len(changed_files)} file(s): {', '.join(changed_files) if changed_files else 'none'}"
            prev_best = best_score
            improved = aggregate is not None and (
                best_score is None
                or (aggregate > best_score if direction == "up" else aggregate < best_score)
            )
            if improved:
                best_score = aggregate
                best_iter = iteration
                no_improvement = 0
                journal.reset()
                evidence_ref = next(iter(iter_digests)) if iter_digests else "no-evidence"
                ledger_row = store.append_ledger(
                    mloop_dir, args.goal_id,
                    {"iter": iteration, "change": change_text, "signal_value": f"{aggregate:.4f}",
                     "decision": "keep", "evidence_ref": evidence_ref, "best_pointer": best_iter},
                    known_evidence=iter_digests,
                )
                append_calibration(
                    mloop_dir, args.goal_id,
                    {"iter": iteration, "predicted": predicted, "realized": "keep",
                     "signal_value": f"{aggregate:.4f}",
                     "prev_best": None if prev_best is None else f"{prev_best:.4f}"},
                )
            else:
                decision = "revert" if aggregate is not None else "unscored"
                restored = journal.revert()
                no_improvement += 1
                ledger_row = store.append_ledger(
                    mloop_dir, args.goal_id,
                    {"iter": iteration, "change": f"reverted {len(restored)} file(s)", "signal_value": "n/a" if aggregate is None else f"{aggregate:.4f}",
                     "decision": decision, "evidence_ref": None, "best_pointer": best_iter},
                )
                append_calibration(
                    mloop_dir, args.goal_id,
                    {"iter": iteration, "predicted": predicted, "realized": decision,
                     "signal_value": "n/a" if aggregate is None else f"{aggregate:.4f}",
                     "prev_best": None if prev_best is None else f"{prev_best:.4f}"},
                )
                breaker = circuit_breaker_tripped(
                    store.read_ledger(mloop_dir, args.goal_id),
                    crash_limit=defaults.crash_circuit if defaults.crash_circuit is not None else CRASH_CIRCUIT,
                    unscored_limit=defaults.unscored_circuit if defaults.unscored_circuit is not None else UNSCORED_CIRCUIT,
                )
                if breaker == "unscored":  # X9: 3 consecutive unscored -> blocked
                    fresh = store.get_goal(args.goal_id)
                    assert fresh is not None
                    if fresh["status"] == "running":
                        transition_goal(store, args.goal_id, "blocked", current=fresh)
                    ledger_rows.append(ledger_row)
                    final_outcome = "circuit_breaker_unscored"
                    break
            ledger_rows.append(ledger_row)
            if turn.summary:
                summary_text = turn.text
                final_outcome = "budget_exhausted"
                break
            # F5.2: budget warn (>=80%) downgrades the goal to report-only
            state_now = store.get_goal(args.goal_id)
            assert state_now is not None
            if goal_budget.state == "warn" and state_now["status"] == "running":
                fresh = store.get_goal(args.goal_id)
                assert fresh is not None
                transition_goal(store, args.goal_id, "report_only", current=fresh)
                _audit(mloop_dir, {"action": "budget_warn_downgrade", "goal_id": args.goal_id})
                final_outcome = "report_only"
                break
            iteration += 1
            rep += 1

        if final_outcome == "budget_exhausted" and not summary_text:
            # X3 at the goal level: rounds/tokens ran out between iterations -
            # one tool-less wrap-up round before stopping (never scores)
            wrapup = AgentLoop(
                model=model_client,
                dispatcher=registry.dispatcher(),
                budget=IterationBudget(rounds_total=0),  # no work rounds: summary fires immediately
                config=LoopConfig(model_name=model_name),
            )
            try:
                wrapup_turn = wrapup.run([Message.user(
                    f"Goal budget exhausted after {len(ledger_rows)} iteration(s). Summarize progress and the next step."
                )])
            except ModelCallError:
                # AC-M4-5: the wrap-up round calls the same provider as the
                # work rounds; a failure here used to escape cli.main as a bare
                # traceback (exit 1, no ledger row) - X1 says crash = ledger
                # row + exit 2. The wrap-up writes nothing unscored (no work
                # rounds, no tools), so unlike the in-loop crash there is no
                # journal revert to do.
                crash_row = store.append_ledger(
                    mloop_dir, args.goal_id,
                    {"iter": iteration,
                     "change": "wrap-up model call failed after retries",
                     "signal_value": "n/a", "decision": "crash", "evidence_ref": None,
                     "best_pointer": best_iter},
                )
                ledger_rows.append(crash_row)
                _audit(mloop_dir, {"action": "wrapup_crash", "goal_id": args.goal_id, "iter": iteration})
                final_outcome = "crash"
            else:
                goal_budget.record_usage(wrapup_turn.usage)
                summary_text = wrapup_turn.text

        # budget exhaustion is the terminal stop (X3: halt + wrap-up + close out
        # -> done). Patience/threshold completions keep the goal running so the
        # user can still compare another variant or continue (4.1 step 7).
        current = store.get_goal(args.goal_id)
        assert current is not None
        if final_outcome == "budget_exhausted" and current["status"] == "running":
            transition_goal(store, args.goal_id, "done", current=current)

        budget_state = goal_budget.state
        store.update_goal(args.goal_id, budget_state=budget_state)
        _audit(mloop_dir, {"action": "run_finished", "goal_id": args.goal_id, "outcome": final_outcome})
        payload = {
            "goal_id": args.goal_id,
            "variant": args.variant,
            "iterations": len(ledger_rows),
            "outcome": final_outcome,
            "best_score": best_score,
            "best_iter": best_iter,
            "budget_state": budget_state,
            "approvals_applied": len(applied),
            "summary": summary_text,
            "ledger": ledger_rows,
            "calibration": calibration_summary(read_calibration(mloop_dir, args.goal_id)),
        }
        # exit codes: crash = environment failure (2); a tripped breaker is a
        # finding needing human unblock (1); controlled stops are success (0)
        if final_outcome in ("crash", "lease_lost"):
            exit_code = EXIT_USAGE
        elif final_outcome.startswith("circuit_breaker"):
            exit_code = EXIT_FINDINGS
        else:
            exit_code = EXIT_OK
        return payload, exit_code
    finally:
        if heartbeat is not None:
            heartbeat.stop()
        if lease_owner is not None:
            try:
                store.release_lease(args.goal_id, lease_owner)
            except Exception:  # noqa: S110, BLE001 - release must never mask the run result
                pass
        store.close()


# ---------------------------------------------------------------- compare


def _resolve_goal_ref(ref: str) -> str:
    if ref.startswith("goal:"):
        return ref[len("goal:"):]
    return ref


def _latest_rep_trials(trials: list[TrialRecord]) -> list[TrialRecord]:
    """F-16 (compare --last): keep only the most recent iteration's rows."""
    live = [trial for trial in trials if not trial.superseded]
    if not live:
        return trials
    top = max(trial.rep for trial in live)
    return [trial for trial in trials if trial.rep == top and not trial.superseded]


def cmd_compare(args: argparse.Namespace) -> tuple[dict, int]:
    mloop_dir = find_mloop_dir()
    goal_id = _resolve_goal_ref(args.goal)
    # variant names become report filename parts (AC-M4-6): no traversal
    assert_no_path_traversal(args.variant_a)
    assert_no_path_traversal(args.variant_b)
    store = Store(mloop_dir / "mloop.db")
    try:
        goal = _goal_or_fail(store, goal_id)
        if not goal["eval_id"]:
            raise UsageError("goal has no eval bound; nothing to compare")
        eval_root = mloop_dir / "evals" / goal["eval_id"]
        eval_obj = _declared_eval(eval_root)
        try:
            require_usable(eval_obj, eval_root)
        except EvalStateError as error:
            raise UsageError(str(error)) from error  # X5 -> exit 2
        trials_a = store.list_trials(eval_id=eval_obj.eval_id, variant=args.variant_a)
        trials_b = store.list_trials(eval_id=eval_obj.eval_id, variant=args.variant_b)
        if args.last:
            trials_a = _latest_rep_trials(trials_a)
            trials_b = _latest_rep_trials(trials_b)
        report = compare_variants(
            eval_obj.eval_id, trials_a, trials_b,
            name_a=args.variant_a, name_b=args.variant_b,
            criterion=eval_obj.criterion,
            total_tasks=eval_obj.task_count,
        )
        payload = report_to_json(report)
        payload["goal_id"] = goal_id
        payload["ledger_ref"] = str(Path(".mloop") / "ledgers" / goal_id / "ledger.jsonl")
        reports_dir = mloop_dir / "reports" / goal_id
        reports_dir.mkdir(parents=True, exist_ok=True)
        report_file = reports_dir / f"{int(time.time())}-{args.variant_a}-vs-{args.variant_b}.json"
        report_file.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        payload["report_file"] = str(report_file)
        return payload, EXIT_OK
    finally:
        store.close()


# ---------------------------------------------------------------- status


def cmd_status(args: argparse.Namespace) -> tuple[dict, int]:
    mloop_dir = find_mloop_dir()
    store = Store(mloop_dir / "mloop.db")
    try:
        goals = store.list_goals()
        for goal in goals:
            rows = store.read_ledger(mloop_dir, goal["goal_id"])
            goal["ledger_rows"] = len(rows)
            # same enrichment as projection.goals_payload (review F3): the
            # same-shape invariant /api/goals == status --json must keep both
            # sides carrying best + calibration
            goal["best"] = best_from_ledger(rows, _metric_direction(goal, mloop_dir))
            goal["calibration"] = calibration_summary(read_calibration(mloop_dir, goal["goal_id"]))
        payload = {"root": str(mloop_dir), "goals": goals}
        return payload, EXIT_OK
    finally:
        store.close()


# ---------------------------------------------------------------- halt / unhalt (F2.6)


def cmd_halt_unhalt(args: argparse.Namespace) -> tuple[dict, int]:
    mloop_dir = find_mloop_dir()
    store = Store(mloop_dir / "mloop.db")
    try:
        on = args.action == "halt"
        store.set_global_flag("kill_flag", "1" if on else "0")
        store.set_kill_flag(on)
        _audit(mloop_dir, {"action": args.action, "global": True})
        payload = {"switch": args.action, "global_kill_flag": on, "goals_updated": len(store.list_goals())}
        return payload, EXIT_OK
    finally:
        store.close()


# ---------------------------------------------------------------- approve (F2.4, AC-M2-7)


def _require_tty() -> None:
    """X12: approve y/n decides as a human at a console; piped stdin refuses."""
    if sys.stdin is None or not sys.stdin.isatty():
        raise UsageError(
            "approve y/n needs an interactive TTY (non-interactive calls refuse, X12); "
            "run it in a real console"
        )


def cmd_approve_list(args: argparse.Namespace) -> tuple[dict, int]:
    mloop_dir = find_mloop_dir()
    store = Store(mloop_dir / "mloop.db")
    try:
        rows = store.list_approvals(pending_only=not args.all)
        return {"approvals": rows}, EXIT_OK
    finally:
        store.close()


def cmd_approve_show(args: argparse.Namespace) -> tuple[dict, int]:
    mloop_dir = find_mloop_dir()
    store = Store(mloop_dir / "mloop.db")
    try:
        row = store.get_approval(args.approval_id)
        if row is None:
            raise UsageError(f"unknown approval: {args.approval_id}")
        return row, EXIT_OK
    finally:
        store.close()


def cmd_approve_decide(args: argparse.Namespace) -> tuple[dict, int]:
    mloop_dir = find_mloop_dir()
    store = Store(mloop_dir / "mloop.db")
    try:
        _require_tty()
        before = store.get_approval(args.approval_id)
        if before is None:
            raise UsageError(f"unknown approval: {args.approval_id}")
        if args.decision == "y":
            if getattr(args, "always", False):
                raise UsageError("--always applies to 'n' only (y means allow once; F-12)")
            decided = decide_approval(store, mloop_dir, args.approval_id, "approved")
        elif args.decision == "n" and args.always:
            decided = decide_approval(store, mloop_dir, args.approval_id, "always_deny")
        elif args.decision == "n":
            decided = decide_approval(store, mloop_dir, args.approval_id, "denied")
        else:
            raise UsageError(f"unknown decision: {args.decision}")
        return decided, EXIT_OK
    finally:
        store.close()


# ---------------------------------------------------------------- budget (5.3)


def cmd_budget_show(args: argparse.Namespace) -> tuple[dict, int]:
    mloop_dir = find_mloop_dir()
    store = Store(mloop_dir / "mloop.db")
    try:
        goal = _goal_or_fail(store, args.goal_id)
        ledger_rows = store.read_ledger(mloop_dir, args.goal_id)
        done_iters = len({row["iter"] for row in ledger_rows})
        payload = {
            "goal_id": goal["goal_id"],
            "budget_rounds": goal["budget_rounds"],
            "budget_tokens": goal["budget_tokens"],
            "rounds_used": max(done_iters, 0),
            "budget_state": goal["budget_state"],
            "status": goal["status"],
        }
        return payload, EXIT_OK
    finally:
        store.close()


def cmd_budget_raise(args: argparse.Namespace) -> tuple[dict, int]:
    mloop_dir = find_mloop_dir()
    store = Store(mloop_dir / "mloop.db")
    try:
        goal = _goal_or_fail(store, args.goal_id)
        if not args.yes:
            raise UsageError("budget raise needs --yes (double-confirm policy)")
        if args.rounds is None and args.tokens is None:
            raise UsageError("budget raise needs --rounds and/or --tokens")
        fields: dict[str, object] = {}
        if args.rounds is not None:
            if args.rounds <= goal["budget_rounds"]:
                raise UsageError(f"--rounds {args.rounds} must exceed current {goal['budget_rounds']}")
            fields["budget_rounds"] = args.rounds
        if args.tokens is not None:
            if args.tokens <= goal["budget_tokens"]:
                raise UsageError(f"--tokens {args.tokens} must exceed current {goal['budget_tokens']}")
            fields["budget_tokens"] = args.tokens
        fields["budget_state"] = "ok"  # a raise un-trips the quota gate; state recomputes on the next run
        store.update_goal(args.goal_id, **fields)
        # report_only -> running via budget raise is the legal recovery edge (4.2)
        current = store.get_goal(args.goal_id)
        assert current is not None
        if current["status"] == "report_only":
            current = transition_goal(store, args.goal_id, "running", current=current)
        _audit(mloop_dir, {"action": "budget_raise", "goal_id": args.goal_id, "fields": sorted(fields)})
        return {"goal_id": args.goal_id, "status": current["status"], **fields}, EXIT_OK
    finally:
        store.close()


# ---------------------------------------------------------------- audit export (5.3)


def cmd_audit(args: argparse.Namespace) -> tuple[dict, int]:
    mloop_dir = find_mloop_dir()
    store = Store(mloop_dir / "mloop.db")
    try:
        goals = store.list_goals()
        if args.goal:
            _goal_or_fail(store, args.goal)  # unknown goal -> UsageError
            single = store.get_goal(args.goal)
            assert single is not None
            goals = [single]
        assert goals is not None
        ledgers = {goal["goal_id"]: store.read_ledger(mloop_dir, goal["goal_id"]) for goal in goals}
        approvals = store.list_approvals()
        payload = {"goals": goals, "approvals": approvals, "ledgers": ledgers, "audit_log": read_audit(mloop_dir)}
        return payload, EXIT_OK
    finally:
        store.close()


# ---------------------------------------------------------------- doctor (F5.3, AC-M2-9)


def cmd_doctor(args: argparse.Namespace) -> tuple[dict, int]:
    try:
        mloop_dir = find_mloop_dir()
    except UsageError:
        payload = {
            "score": 0,
            "exit_code": 2,
            "findings": [{"name": "skeleton", "severity": "block", "deduction": 100,
                          "action": "run 'mloop init' to create .mloop/"}],
            "top_actions": ["run 'mloop init' to create .mloop/"],
        }
        return payload, EXIT_USAGE
    repo_root = mloop_dir.parent
    payload, code = doctor_payload(repo_root)
    return payload, (EXIT_OK if code == 0 else (EXIT_FINDINGS if code == 1 else EXIT_USAGE))


# ---------------------------------------------------------------- board (F6.2, M3)


def cmd_board(args: argparse.Namespace) -> tuple[dict | None, int]:
    mloop_dir = find_mloop_dir()
    if not 1 <= args.port <= 65535:
        raise UsageError(f"port must be 1-65535, got {args.port}")
    # bind before any output (review F2/F4): a taken port is a usage error
    # (exit 2), never a traceback or a silent second instance
    try:
        server = BoardServer(mloop_dir, args.port)
    except OSError as error:
        raise UsageError(f"cannot bind port {args.port} (in use or unavailable): {error}") from error
    bound_port = server.server_address[1]
    payload = {"root": str(mloop_dir), "url": f"http://127.0.0.1:{bound_port}/", "port": bound_port}
    if getattr(args, "json", False):
        # the startup payload is printed exactly once, before serving; returning
        # None keeps main() from re-printing it after Ctrl+C
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        sys.stdout.flush()
        serve_board(server, announce=False)
    else:
        serve_board(server, announce=True)
    return None, EXIT_OK


# ---------------------------------------------------------------- parser + main


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="mloop", description="MLoop agent loop platform")
    parser.add_argument("--json", action="store_true", help="render the same payload as JSON")
    sub = parser.add_subparsers(dest="command", required=True)

    p_init = sub.add_parser("init")
    p_init.add_argument("--yes", action="store_true", help="skip the TTY four-question wizard")
    p_init.set_defaults(func=cmd_init)

    eval_parser = sub.add_parser("eval")
    eval_sub = eval_parser.add_subparsers(dest="eval_command", required=True)
    p_new = eval_sub.add_parser("new")
    p_new.add_argument("eval_id")
    p_new.add_argument("--tasks-dir", required=True)
    p_new.add_argument("--signal", default="tests", choices=SIGNAL_CHOICES)
    p_new.set_defaults(func=cmd_eval_new, adopt=False)
    p_adopt = eval_sub.add_parser("adopt")
    p_adopt.add_argument("eval_id")
    p_adopt.add_argument("--tasks-dir", required=True)
    p_adopt.add_argument("--signal", default="tests")
    p_adopt.set_defaults(func=cmd_eval_new, adopt=True)
    p_check = eval_sub.add_parser("check")
    p_check.add_argument("eval_id")
    p_check.set_defaults(func=cmd_eval_check)
    p_freeze = eval_sub.add_parser("freeze")
    p_freeze.add_argument("eval_id")
    p_freeze.add_argument("--yes", action="store_true")
    p_freeze.set_defaults(func=cmd_eval_freeze)
    p_repair = eval_sub.add_parser("repair")
    p_repair.add_argument("eval_id")
    p_repair.add_argument("--reason", required=True)
    p_repair.set_defaults(func=cmd_eval_repair)

    goal_parser = sub.add_parser("goal")
    goal_sub = goal_parser.add_subparsers(dest="goal_command", required=True)
    p_gnew = goal_sub.add_parser("new")
    p_gnew.add_argument("--title", required=True)
    p_gnew.add_argument("--eval", dest="eval_id", default=None)
    p_gnew.add_argument("--template", default="optimize-loop")
    p_gnew.add_argument("--budget-rounds", type=int, default=None,
                        help="default: the template's declared termination budget, else 8")
    p_gnew.set_defaults(func=cmd_goal_new)
    p_glist = goal_sub.add_parser("list")
    p_glist.set_defaults(func=cmd_goal_list)
    p_gshow = goal_sub.add_parser("show")
    p_gshow.add_argument("goal_id")
    p_gshow.set_defaults(func=cmd_goal_show)
    for action in ("pause", "resume", "unblock", "archive", "delete", "lease", "done"):
        p_g = goal_sub.add_parser(action)
        p_g.add_argument("goal_id")
        p_g.add_argument("--yes", action="store_true")
        if action == "lease":
            p_g.add_argument("--force", action="store_true",
                             help="required: takeover kills an existing lease (X10, audited)")
        p_g.set_defaults(func=cmd_goal_lifecycle, action=action)

    p_run = sub.add_parser("run")
    p_run.add_argument("--goal", dest="goal_id", required=True)
    p_run.add_argument("--variant", default="candidate")
    p_run.add_argument("--resume", action="store_true")
    p_run.add_argument("--termination", choices=VALID_TERMINATIONS, default=None,
                       help="default: the bound template's termination declaration, else budget")
    p_run.add_argument("--patience", type=int, default=None,
                       help="default: the bound template's patience, else 3")
    p_run.add_argument("--threshold", type=float, default=None)
    p_run.add_argument("--approval", choices=("off", "required"), default="off",
                       help="required = repo-mutating writes queue for human approval (X6b)")
    p_run.set_defaults(func=cmd_run)

    p_compare = sub.add_parser("compare")
    p_compare.add_argument("goal")
    p_compare.add_argument("variant_a")
    p_compare.add_argument("variant_b")
    p_compare.add_argument("--last", action="store_true")
    p_compare.set_defaults(func=cmd_compare)

    sub.add_parser("status").set_defaults(func=cmd_status)

    for switch in ("halt", "unhalt"):
        sub.add_parser(switch).set_defaults(func=cmd_halt_unhalt, action=switch)

    approve_parser = sub.add_parser("approve")
    approve_sub = approve_parser.add_subparsers(dest="approve_command", required=True)
    p_alist = approve_sub.add_parser("list")
    p_alist.add_argument("--all", action="store_true", help="include decided rows")
    p_alist.set_defaults(func=cmd_approve_list)
    p_ashow = approve_sub.add_parser("show")
    p_ashow.add_argument("approval_id")
    p_ashow.set_defaults(func=cmd_approve_show)
    for decision in ("y", "n"):
        p_adec = approve_sub.add_parser(decision)
        p_adec.add_argument("approval_id")
        p_adec.add_argument("--always", action="store_true", help="n --always = always_deny for this goal")
        p_adec.set_defaults(func=cmd_approve_decide, decision=decision)

    budget_parser = sub.add_parser("budget")
    budget_sub = budget_parser.add_subparsers(dest="budget_command", required=True)
    p_bshow = budget_sub.add_parser("show")
    p_bshow.add_argument("goal_id")
    p_bshow.set_defaults(func=cmd_budget_show)
    p_braise = budget_sub.add_parser("raise")
    p_braise.add_argument("goal_id")
    p_braise.add_argument("--rounds", type=int, default=None)
    p_braise.add_argument("--tokens", type=int, default=None)
    p_braise.add_argument("--yes", action="store_true")
    p_braise.set_defaults(func=cmd_budget_raise)

    p_audit = sub.add_parser("audit")
    p_audit.add_argument("--goal", dest="goal", default=None)
    p_audit.set_defaults(func=cmd_audit)

    sub.add_parser("doctor").set_defaults(func=cmd_doctor)

    p_board = sub.add_parser("board", help="local read-only projection (loopback, F6.2)")
    p_board.add_argument("--port", type=int, default=DEFAULT_PORT)
    p_board.set_defaults(func=cmd_board)
    return parser


def render_human(payload: dict) -> str:
    lines: list[str] = []
    if "verdict_level" in payload and "verdict_recommendation" in payload:
        # AC-M6-4: surface the four-level verdict and its catalog recommendation
        # at the top of human compare output (same source as --json).
        lines.append(f"verdict: {payload['verdict_level']} — {payload['verdict_recommendation']}")
    for key, value in payload.items():
        if isinstance(value, list):
            lines.append(f"{key}: {len(value)} item(s)")
            for item in value[:5]:
                if isinstance(item, dict):
                    brief = {k: item[k] for k in list(item)[:4]}
                    lines.append(f"  - {json.dumps(brief, ensure_ascii=False)[:160]}")
                else:
                    lines.append(f"  - {item}")
        elif isinstance(value, dict):
            lines.append(f"{key}: {json.dumps(value, ensure_ascii=False)[:200]}")
        else:
            lines.append(f"{key}: {value}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        payload, code = args.func(args)
    except UsageError as error:
        print(f"error: {error}", file=sys.stderr)
        return EXIT_USAGE
    except GuardViolation as error:
        print(f"guard violation: {error}", file=sys.stderr)
        return EXIT_USAGE
    except StorageError as error:
        print(f"storage error: {error}", file=sys.stderr)
        return EXIT_USAGE
    except EvalStateError as error:
        # policy/state refusals that reach main (e.g. repair on a valid eval) are usage errors
        print(f"eval state error: {error}", file=sys.stderr)
        return EXIT_USAGE
    except EvalValidationError as error:
        print(f"eval validation error: {error}", file=sys.stderr)
        return EXIT_USAGE
    except TransitionError as error:
        print(f"transition error: {error}", file=sys.stderr)
        return EXIT_USAGE
    except ApprovalError as error:
        print(f"approval error: {error}", file=sys.stderr)
        return EXIT_USAGE
    except TemplateError as error:
        print(f"template error: {error}", file=sys.stderr)
        return EXIT_USAGE
    except SafetyConfigError as error:
        # F-09: a malformed safety.yaml fails closed - no run proceeds on it
        print(f"safety config error: {error}", file=sys.stderr)
        return EXIT_USAGE
    except json.JSONDecodeError as error:
        print(f"invalid JSON: {error}", file=sys.stderr)
        return EXIT_USAGE
    if payload is None:
        # streaming/long-running commands (board) printed their own output
        return code
    if getattr(args, "json", False):
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(render_human(payload))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
