"""MLoop CLI: init / eval / goal / run / compare / status (TASK-12, ITEM-25).

Exit codes: 0 = success, 1 = findings or warnings, 2 = usage or environment
errors. ``--json`` renders the same data objects the human output renders
(one source, two renderings). ``run`` refuses refusals with exit 2 (X5/X6/X10
gates); the model client is built from config, tests inject a fake via
``mloop.cli._build_model_client`` monkeypatching.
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

from mloop.assets import TemplateError, load_template
from mloop.budget import IterationBudget, TerminationChecker, TerminationPolicy
from mloop.errors import ModelCallError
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
from mloop.llm.config import LLMConfig
from mloop.loop import AgentLoop, LoopConfig
from mloop.messages import Message
from mloop.storage import StorageError, Store
from mloop.tools import ToolRegistry
from mloop.types import ToolEffect, ToolSpec

EXIT_OK = 0
EXIT_FINDINGS = 1
EXIT_USAGE = 2

VALID_TERMINATIONS = ("budget", "patience", "threshold", "dry")

MLOOP_TOML_TEMPLATE = """\
# MLoop defaults (spec 5.4). Goal-level flags may override these.
[budget]
rounds = 8
tokens = 200000

[termination]
patience = 3
"""

SAFETY_YAML_TEMPLATE = """\
# MLoop hard denylist (F2.7, enforced from M2). Path patterns, one per line.
denylist: []
max_files: 200
"""


class UsageError(Exception):
    """Exit-2 condition: bad usage or a refused environment state."""


def new_uuid_v7() -> str:
    """RFC 9562 UUIDv7 (stdlib gains uuid7 only in 3.14; 3.12 builds it here)."""
    ts_ms = time.time_ns() // 1_000_000
    rand = uuid.uuid4().bytes
    value = (
        ts_ms.to_bytes(6, "big")
        + bytes([(rand[6] & 0x0F) | 0x70])
        + rand[7:8]
        + bytes([(rand[8] & 0x3F) | 0x80])
        + rand[9:16]
    )
    return str(uuid.UUID(bytes=value))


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


# ---------------------------------------------------------------- init


def cmd_init(args: argparse.Namespace) -> tuple[dict, int]:
    root = Path.cwd()
    mloop_dir = root / ".mloop"
    if mloop_dir.exists():
        raise UsageError(".mloop/ already exists; init refuses to overwrite")
    mloop_dir.mkdir()
    (mloop_dir / "ledgers").mkdir()
    (mloop_dir / "evals").mkdir()
    (mloop_dir / "runs").mkdir()
    (mloop_dir / "reports").mkdir()
    (mloop_dir / "mloop.toml").write_text(MLOOP_TOML_TEMPLATE, encoding="utf-8")
    (mloop_dir / "safety.yaml").write_text(SAFETY_YAML_TEMPLATE, encoding="utf-8")
    store = Store(mloop_dir / "mloop.db")
    store.close()
    payload = {"initialized": True, "root": str(mloop_dir), "defaults": {"budget_rounds": 8, "budget_tokens": 200000}}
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
            shutil.copytree(overlay_src, eval_root / overlay, dirs_exist_ok=True)
    return copied


def _declared_eval(eval_root: Path) -> Eval:
    return load_eval(eval_root)


def cmd_eval_new(args: argparse.Namespace) -> tuple[dict, int]:
    mloop_dir = find_mloop_dir()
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
    eval_root = mloop_dir / "evals" / args.eval_id
    eval_obj = _declared_eval(eval_root)
    store = Store(mloop_dir / "mloop.db")
    try:
        try:
            require_usable(eval_obj, eval_root)  # frozen+changed -> invalid (X5)
        except EvalStateError as error:
            return {"eval_id": eval_obj.eval_id, "validity": eval_obj.validity, "error": str(error), "checks": []}, EXIT_FINDINGS
        checker = EvalChecker(eval_obj, eval_root, base_workspace=Path.cwd())
        report = checker.run()
        if report.ok:
            eval_obj.validity = "valid"
            eval_obj.save(eval_root)
            store.upsert_eval(eval_obj.eval_id, eval_obj.signal_type, eval_obj.task_count, validity="valid")
            payload = {"eval_id": eval_obj.eval_id, "validity": "valid", "checks": [r.__dict__ for r in report.results], "preview": report.preview}
            return payload, EXIT_OK
        payload = {"eval_id": eval_obj.eval_id, "validity": eval_obj.validity, "checks": [r.__dict__ for r in report.results], "preview": report.preview}
        return payload, EXIT_FINDINGS
    finally:
        store.close()


def cmd_eval_freeze(args: argparse.Namespace) -> tuple[dict, int]:
    mloop_dir = find_mloop_dir()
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
    payload = {"eval_id": frozen.eval_id, "validity": "frozen", "freeze_digest": frozen.freeze_digest}
    return payload, EXIT_OK


def cmd_eval_repair(args: argparse.Namespace) -> tuple[dict, int]:
    mloop_dir = find_mloop_dir()
    eval_root = mloop_dir / "evals" / args.eval_id
    eval_obj = _declared_eval(eval_root)
    repaired = repair(eval_obj, eval_root, args.reason)
    store = Store(mloop_dir / "mloop.db")
    try:
        store.upsert_eval(
            repaired.eval_id, repaired.signal_type, repaired.task_count,
            validity="valid", repair_reason=repaired.repair_reason, freeze_digest=None, frozen_at=None,
        )
    finally:
        store.close()
    payload = {"eval_id": repaired.eval_id, "validity": "valid", "repair_reason": repaired.repair_reason}
    return payload, EXIT_OK


# ---------------------------------------------------------------- goal


def cmd_goal_new(args: argparse.Namespace) -> tuple[dict, int]:
    mloop_dir = find_mloop_dir()
    store = Store(mloop_dir / "mloop.db")
    try:
        if args.eval_id:
            eval_root = mloop_dir / "evals" / args.eval_id
            if not eval_root.is_dir():
                raise UsageError(f"eval {args.eval_id} does not exist under .mloop/evals/")
        try:
            load_template(args.template)
        except TemplateError as error:
            raise UsageError(str(error)) from error
        goal_id = new_uuid_v7()
        store.insert_goal(
            {
                "goal_id": goal_id,
                "title": args.title,
                "template_id": args.template,
                "eval_id": args.eval_id,
                "budget_rounds": args.budget_rounds,
            }
        )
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
        now = int(time.time())
        if action == "pause":
            store.update_goal(args.goal_id, status="paused", pause_reason="manual", paused_at=now)
        elif action == "resume" or action == "unblock":
            store.update_goal(args.goal_id, status="running", pause_reason=None, paused_at=None)
        elif action == "archive":
            if goal["status"] not in ("done", "blocked"):
                raise UsageError(f"archive allowed from done/blocked, goal is {goal['status']!r}")
            store.update_goal(args.goal_id, status="archived")
        elif action == "delete":
            if not args.yes:
                raise UsageError("goal delete needs --yes (double-confirm policy)")
            with store._transaction():
                store._conn.execute("DELETE FROM todos WHERE goal_id=?", (args.goal_id,))
                store._conn.execute("DELETE FROM approvals WHERE goal_id=?", (args.goal_id,))
                store._conn.execute("DELETE FROM goals WHERE goal_id=?", (args.goal_id,))
            return {"goal_id": args.goal_id, "status": "deleted"}, EXIT_OK
        elif action == "lease":
            acquired = store.acquire_lease(args.goal_id, owner=f"forced:{int(time.time())}", ttl_seconds=600)
            (mloop_dir / "audit.jsonl").open("a", encoding="utf-8").write(
                json.dumps({"action": "lease_force", "goal_id": args.goal_id, "ts": now}) + "\n"
            )
            return {"goal_id": args.goal_id, "lease_acquired": bool(acquired), "forced": True}, EXIT_OK
        else:
            raise UsageError(f"unknown goal action: {action}")
        updated = store.get_goal(args.goal_id)
        assert updated is not None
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
    """Real path: provider config via MLOOP_LLM_CONFIG (JSON) or env key."""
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


def _run_tool_registry(workspace: Path, eval_root: Path, journal: FileJournal) -> ToolRegistry:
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
        journal.record(target)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(str(arguments["content"]), encoding="utf-8")
        return {"written": str(arguments["path"]), "bytes": len(str(arguments["content"]))}

    return registry


def cmd_run(args: argparse.Namespace) -> tuple[dict, int]:
    mloop_dir = find_mloop_dir()
    store = Store(mloop_dir / "mloop.db")
    lease_owner: str | None = None
    try:
        goal = _goal_or_fail(store, args.goal_id)
        now = int(time.time())
        # gate sequence (spec 4.1 step 4): kill -> lease -> eval binding -> quota -> approvals
        if goal["kill_flag"]:
            raise UsageError("kill switch is active; run refuses to start (halt first removed with unhalt)")
        if not goal["eval_id"]:
            raise UsageError("goal has no eval bound; bind with 'mloop goal new --eval' (keep hard gate)")
        if goal["status"] in ("paused", "blocked", "archived", "done"):
            raise UsageError(f"goal status {goal['status']!r} refuses run")
        lease_owner = f"run:{now}"
        if not store.acquire_lease(args.goal_id, owner=lease_owner, ttl_seconds=600):
            lease_owner = None
            raise UsageError("lease conflict: another runner owns this goal (X10)")
        eval_root = mloop_dir / "evals" / goal["eval_id"]
        eval_obj = _declared_eval(eval_root)
        try:
            require_usable(eval_obj, eval_root)  # X5 gate before any keep
        except EvalStateError as error:
            raise UsageError(str(error)) from error
        pending = store._conn.execute("SELECT COUNT(*) AS n FROM approvals WHERE decision IS NULL").fetchone()["n"]
        if pending:
            raise UsageError(f"{pending} approval(s) pending; run refuses (approval queue not empty)")

        termination = args.termination or "budget"
        if termination == "dry":
            payload = {"goal_id": args.goal_id, "variant": args.variant, "iterations": 0, "outcome": "dry", "ledger": []}
            return payload, EXIT_OK

        prior = store._conn.execute(
            "SELECT COUNT(*) AS n FROM trials WHERE eval_id=? AND variant=?",
            (eval_obj.eval_id, args.variant),
        ).fetchone()["n"]
        if prior or args.resume:
            raise UsageError(
                "variant already has trials or --resume requested; the rerun/resume "
                "protocol (spec X1/X2 supersede+rep+1) is not implemented yet - "
                "use a fresh goal or a fresh variant name"
            )

        tasks = load_tasks(eval_root)
        workspace = Path.cwd()
        model_client = _build_model_client()
        journal = FileJournal()
        registry = _run_tool_registry(workspace, eval_root, journal)
        goal_budget = IterationBudget(rounds_total=goal["budget_rounds"], tokens_total=goal["budget_tokens"])
        checker = TerminationChecker(TerminationPolicy(patience=args.patience, threshold=args.threshold))
        no_improvement = 0
        best_score: float | None = None
        best_iter: int | None = None
        ledger_rows: list[dict] = []
        trial_digests: set[str] = set()
        summary_text = ""
        final_outcome = "completed"
        iteration = 0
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
                restored = journal.revert()
                crash_row = store.append_ledger(
                    mloop_dir, args.goal_id,
                    {"iter": iteration,
                     "change": f"model call failed after retries; reverted {len(restored)} file(s)",
                     "signal_value": "n/a", "decision": "crash", "evidence_ref": None,
                     "best_pointer": best_iter},
                )
                ledger_rows.append(crash_row)
                final_outcome = "crash"
                break
            goal_budget.record_usage(turn.usage)

            # score the workspace as it stands after this iteration
            runner = EvalRunner(eval_obj, eval_root, workspace=workspace)
            run_result = runner.run_tasks(tasks, variant=args.variant, rep=iteration)
            iter_digests: set[str] = set()
            runs_dir = mloop_dir / "runs" / args.goal_id / str(iteration)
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
                trial_digests.add(digest)
                trial = TrialRecord(
                    trial_id=str(uuid.uuid4()),
                    eval_id=eval_obj.eval_id,
                    variant=args.variant,
                    task_id=result.task_id,
                    rep=iteration,
                    outcome=result.outcome,
                    score=result.score,
                    evidence_digest=digest,
                    settlement_id=f"{args.goal_id}:{args.variant}:{result.task_id}:{iteration}",
                )
                validate_trial_provenance(trial, eval_obj.criterion, trial_digests)
                store.record_trial_settlement(trial)

            scores = [r.score for r in run_result.results if r.outcome == TrialOutcome.SCORED and r.score is not None]
            aggregate = sum(scores) / len(scores) if scores and len(scores) == len(run_result.results) else None
            changed_files = journal.changed()
            change_text = f"wrote {len(changed_files)} file(s): {', '.join(changed_files) if changed_files else 'none'}"
            if aggregate is not None and (best_score is None or aggregate > best_score):
                decision = "keep"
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
            else:
                decision = "revert" if not turn.summary else "unscored"
                restored = journal.revert()
                no_improvement += 1
                ledger_row = store.append_ledger(
                    mloop_dir, args.goal_id,
                    {"iter": iteration, "change": f"reverted {len(restored)} file(s)", "signal_value": "n/a" if aggregate is None else f"{aggregate:.4f}",
                     "decision": decision, "evidence_ref": None, "best_pointer": best_iter},
                )
            ledger_rows.append(ledger_row)
            if turn.summary:
                summary_text = turn.text
                final_outcome = "budget_exhausted"
                break
            iteration += 1

        if final_outcome == "budget_exhausted" and not summary_text:
            # X3 at the goal level: rounds/tokens ran out between iterations -
            # one tool-less wrap-up round before stopping (never scores)
            wrapup = AgentLoop(
                model=model_client,
                dispatcher=registry.dispatcher(),
                budget=IterationBudget(rounds_total=0),  # no work rounds: summary fires immediately
                config=LoopConfig(model_name=model_name),
            )
            wrapup_turn = wrapup.run([Message.user(
                f"Goal budget exhausted after {len(ledger_rows)} iteration(s). Summarize progress and the next step."
            )])
            goal_budget.record_usage(wrapup_turn.usage)
            summary_text = wrapup_turn.text

        budget_state = goal_budget.state
        store.update_goal(args.goal_id, budget_state=budget_state)
        payload = {
            "goal_id": args.goal_id,
            "variant": args.variant,
            "iterations": len(ledger_rows),
            "outcome": final_outcome,
            "best_score": best_score,
            "best_iter": best_iter,
            "budget_state": budget_state,
            "summary": summary_text,
            "ledger": ledger_rows,
        }
        # a recorded crash is an environment failure (spec exit codes: 2), not success
        return payload, (EXIT_USAGE if final_outcome == "crash" else EXIT_OK)
    finally:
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


def cmd_compare(args: argparse.Namespace) -> tuple[dict, int]:
    mloop_dir = find_mloop_dir()
    goal_id = _resolve_goal_ref(args.goal)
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
            goal["ledger_rows"] = len(store.read_ledger(mloop_dir, goal["goal_id"]))
        payload = {"root": str(mloop_dir), "goals": goals}
        return payload, EXIT_OK
    finally:
        store.close()


# ---------------------------------------------------------------- parser + main


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="mloop", description="MLoop agent loop platform")
    parser.add_argument("--json", action="store_true", help="render the same payload as JSON")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("init").set_defaults(func=cmd_init)

    eval_parser = sub.add_parser("eval")
    eval_sub = eval_parser.add_subparsers(dest="eval_command", required=True)
    p_new = eval_sub.add_parser("new")
    p_new.add_argument("eval_id")
    p_new.add_argument("--tasks-dir", required=True)
    p_new.add_argument("--signal", default="tests", choices=("tests", "metric", "scalar", "rubric", "claims"))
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
    p_gnew.add_argument("--budget-rounds", type=int, default=8)
    p_gnew.set_defaults(func=cmd_goal_new)
    p_glist = goal_sub.add_parser("list")
    p_glist.set_defaults(func=cmd_goal_list)
    p_gshow = goal_sub.add_parser("show")
    p_gshow.add_argument("goal_id")
    p_gshow.set_defaults(func=cmd_goal_show)
    for action in ("pause", "resume", "unblock", "archive", "delete", "lease"):
        p_g = goal_sub.add_parser(action)
        p_g.add_argument("goal_id")
        p_g.add_argument("--yes", action="store_true")
        p_g.set_defaults(func=cmd_goal_lifecycle, action=action)

    p_run = sub.add_parser("run")
    p_run.add_argument("--goal", dest="goal_id", required=True)
    p_run.add_argument("--variant", default="candidate")
    p_run.add_argument("--resume", action="store_true")
    p_run.add_argument("--termination", choices=VALID_TERMINATIONS, default=None)
    p_run.add_argument("--patience", type=int, default=3)
    p_run.add_argument("--threshold", type=float, default=None)
    p_run.set_defaults(func=cmd_run)

    p_compare = sub.add_parser("compare")
    p_compare.add_argument("goal")
    p_compare.add_argument("variant_a")
    p_compare.add_argument("variant_b")
    p_compare.add_argument("--last", action="store_true")
    p_compare.set_defaults(func=cmd_compare)

    sub.add_parser("status").set_defaults(func=cmd_status)
    return parser


def render_human(payload: dict) -> str:
    lines: list[str] = []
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
    except json.JSONDecodeError as error:
        print(f"invalid JSON: {error}", file=sys.stderr)
        return EXIT_USAGE
    if getattr(args, "json", False):
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(render_human(payload))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
