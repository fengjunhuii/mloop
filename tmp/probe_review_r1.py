"""Independent review probe (phase_03_review): verifies candidate findings.

Read-only vs src/tests; all state under tempfile dirs. Each PROBE prints a
PASS/FAIL line where PASS = the hypothesized behavior was reproduced.
"""

from __future__ import annotations

import contextlib
import io
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "tests" / "fixtures"))
sys.path.insert(0, str(ROOT / "src"))

from fake_provider import FakeModelClient, text_response  # noqa: E402
from helpers_evals import GOOD_SOLUTION, make_eval_dir  # noqa: E402

from mloop import cli  # noqa: E402
from mloop.evals.model import TrialOutcome, TrialRecord  # noqa: E402
from mloop.llm.types import LLMResponse, StopReason  # noqa: E402
from mloop.messages import TextPart, ToolCallPart  # noqa: E402
from mloop.safety import SafetyPolicy, denylist_hit, normalize_relpath  # noqa: E402
from mloop.storage import Store  # noqa: E402
from mloop.types import TokenUsage  # noqa: E402

RESULTS: list[tuple[str, bool, str]] = []


def check(name: str, cond: bool, detail: str = "") -> None:
    RESULTS.append((name, bool(cond), detail))
    print(f"[{'REPRODUCED' if cond else 'NOT-SEEN'}] {name} :: {detail}", flush=True)


def cli_capture(cwd: Path, argv: list[str]) -> tuple[int, str]:
    previous = os.getcwd()
    os.chdir(cwd)
    buffer = io.StringIO()
    try:
        with contextlib.redirect_stdout(buffer):
            code = cli.main(argv)
    except SystemExit as exc:  # argparse errors
        return int(exc.code or 0), buffer.getvalue()
    finally:
        os.chdir(previous)
    return code, buffer.getvalue()


def prepare(tmp: Path, budget_rounds: int = 8, with_eval: bool = True) -> tuple[Path, str]:
    workspace = tmp / "repo"
    workspace.mkdir(parents=True)
    (workspace / "calculator.py").write_text(
        "def add(a, b):\n    raise NotImplementedError\n", encoding="utf-8")
    cli_capture(workspace, ["init"])
    if with_eval:
        source = make_eval_dir(tmp / "evalsrc")
        cli_capture(workspace, ["eval", "new", "demo-fix", "--tasks-dir", str(source)])
        cli_capture(workspace, ["eval", "check", "demo-fix"])
        cli_capture(workspace, ["eval", "freeze", "demo-fix", "--yes"])
    cli_capture(workspace, ["goal", "new", "--title", "probe",
                            "--eval", "demo-fix" if with_eval else None,
                            "--budget-rounds", str(budget_rounds)])
    _, out = cli_capture(workspace, ["--json", "goal", "list"])
    return workspace, json.loads(out)["goals"][-1]["goal_id"]


def tool_write(path: str, content: str) -> LLMResponse:
    return LLMResponse(
        parts=(ToolCallPart(id="c1", name="write_file",
                            arguments={"path": path, "content": content}),),
        stop_reason=StopReason.TOOL_USE,
        usage=TokenUsage(input_tokens=10, output_tokens=5),
    )


# ---------------------------------------------------------------- PROBE A: dry run moves draft->running
tmp = Path(tempfile.mkdtemp(prefix="probeA-"))
workspace, goal_id = prepare(tmp)
code, _ = cli_capture(workspace, ["run", "--goal", goal_id, "--termination", "dry"])
store = Store(workspace / ".mloop" / "mloop.db")
status_after_dry = store.get_goal(goal_id)["status"]
store.close()
check("A/dry-transition-draft-running", status_after_dry == "running",
      f"dry exit={code}, goal.status after dry = {status_after_dry!r} "
      f"(code comment says 'goal state untouched')")

# ---------------------------------------------------------------- PROBE B: goal resume on draft w/o eval bypasses edge precondition
tmp = Path(tempfile.mkdtemp(prefix="probeB-"))
workspace, goal_id = prepare(tmp, with_eval=False)
code, out = cli_capture(workspace, ["goal", "resume", goal_id])
store = Store(workspace / ".mloop" / "mloop.db")
row = store.get_goal(goal_id)
store.close()
check("B/resume-draft-no-eval-edge", row is not None and row["status"] == "running" and not row["eval_id"],
      f"resume exit={code}, status={row['status'] if row else None}, eval={row['eval_id'] if row else None} "
      f"(spec 4.2: draft->running requires eval bound + quota ok)")

# ---------------------------------------------------------------- PROBE C: --resume steals a LIVE holder's lease
tmp = Path(tempfile.mkdtemp(prefix="probeC-"))
workspace, goal_id = prepare(tmp)
holder = Store(workspace / ".mloop" / "mloop.db")
acquired = holder.acquire_lease(goal_id, owner="live-runner-A", ttl_seconds=600)
holder.close()
original = cli._build_model_client
cli._build_model_client = lambda: FakeModelClient(responses=[text_response("x")] * 20)
try:
    code_resume, _ = cli_capture(workspace, ["--json", "run", "--goal", goal_id,
                                             "--variant", "v", "--resume", "--patience", "1"])
    code_plain, _ = cli_capture(workspace, ["--json", "run", "--goal", goal_id,
                                            "--variant", "w", "--patience", "1"])
finally:
    cli._build_model_client = original
check("C/resume-steals-live-lease", bool(acquired) and code_resume == 0 and code_plain == 2,
      f"holder A acquired={acquired} (ttl 600s, holder alive); run --resume exit={code_resume} "
      f"(took over and ran); run without --resume exit={code_plain} (mutex refuses)")

# ---------------------------------------------------------------- PROBE D: resume after kill-window -> ledger/trial divergence
tmp = Path(tempfile.mkdtemp(prefix="probeD-"))
workspace, goal_id = prepare(tmp)
original = cli._build_model_client
cli._build_model_client = lambda: FakeModelClient(
    responses=[tool_write("calculator.py", GOOD_SOLUTION), text_response("done iter0"),
               text_response("hold")])
try:
    code_a, _ = cli_capture(workspace, ["run", "--goal", goal_id, "--variant", "cand",
                                        "--patience", "1"])
finally:
    cli._build_model_client = original
# simulate the crash window: trials for rep=1 are settled, the ledger row is not yet written
ledger_file = workspace / ".mloop" / "ledgers" / goal_id / "ledger.jsonl"
lines = ledger_file.read_text(encoding="utf-8").splitlines()
dropped = lines[-1]
ledger_file.write_text("\n".join(lines[:-1]) + "\n", encoding="utf-8")


class Breaker:
    """Deletes the scored module each turn (text-only -> unscored iterations)."""

    def __init__(self) -> None:
        self.calls = 0

    def complete(self, request):
        self.calls += 1
        target = Path.cwd() / "calculator.py"
        if target.exists():
            target.unlink()
        return text_response("broke it")


original = cli._build_model_client
cli._build_model_client = lambda: Breaker()
try:
    code_b, _ = cli_capture(workspace, ["run", "--goal", goal_id, "--variant", "cand",
                                        "--resume", "--patience", "99"])
finally:
    cli._build_model_client = original
store = Store(workspace / ".mloop" / "mloop.db")
try:
    trials = store.list_trials(eval_id="demo-fix", variant="cand")
    ledger = store.read_ledger(workspace / ".mloop", goal_id)
finally:
    store.close()
rep1_trials = [t for t in trials if t.rep == 1]
iter1_rows = [r for r in ledger if r["iter"] == 1]
digest_now = None
ev_file = workspace / ".mloop" / "runs" / goal_id / "1" / "task-001.json"
if ev_file.is_file():
    import hashlib
    digest_now = hashlib.sha256(ev_file.read_bytes()).hexdigest()
stale = [t for t in rep1_trials if t.outcome == TrialOutcome.SCORED and t.score == 1.0]
digest_mismatch = bool(stale) and digest_now is not None and all(
    t.evidence_digest != digest_now for t in stale)
check("D/kill-window-trial-ledger-divergence",
      bool(stale) and iter1_rows and iter1_rows[0]["decision"] == "unscored" and digest_mismatch,
      f"runA exit={code_a} resume exit={code_b}; dropped-row={dropped[:60]!r}; "
      f"rep1 trials scored 1.0: {len(stale)}; ledger iter1: "
      f"{[r['decision'] for r in iter1_rows]}; evidence digest overwritten under the stale rows: {digest_mismatch}")

# ---------------------------------------------------------------- PROBE E: contract `goal lease --force` flag missing
tmp = Path(tempfile.mkdtemp(prefix="probeE-"))
workspace, goal_id = prepare(tmp)
code_force, out_force = cli_capture(workspace, ["goal", "lease", goal_id, "--force"])
code_plain, out_plain = cli_capture(workspace, ["goal", "lease", goal_id])
check("E/lease-force-flag-contract", code_force != 0 and code_plain == 0,
      f"`goal lease <id> --force` exit={code_force} (contract 5.3 names --force); "
      f"`goal lease <id>` (no flag) exit={code_plain} force-acquired anyway")

# ---------------------------------------------------------------- PROBE F: pending approval of ANOTHER goal blocks this run
tmp = Path(tempfile.mkdtemp(prefix="probeF-"))
workspace, goal_id = prepare(tmp)
store = Store(workspace / ".mloop" / "mloop.db")
cli_capture(workspace, ["goal", "new", "--title", "second", "--eval", "demo-fix"])
_, out = cli_capture(workspace, ["--json", "goal", "list"])
other = json.loads(out)["goals"][-1]["goal_id"]
from mloop.approvals import request_approval  # noqa: E402

request_approval(store, workspace / ".mloop", other, "write_file", {"path": "x"})
store.close()
original = cli._build_model_client
cli._build_model_client = lambda: FakeModelClient(responses=[text_response("x")] * 20)
try:
    code, _ = cli_capture(workspace, ["--json", "run", "--goal", goal_id,
                                      "--variant", "v", "--termination", "dry"])
finally:
    cli._build_model_client = original
check("F/cross-goal-pending-approval-blocks", code == 2,
      f"goal {goal_id[:8]} run exit={code} while the pending approval belongs to goal {other[:8]} "
      f"(queue gate is global, not per-goal)")

# ---------------------------------------------------------------- PROBE G: normalize/denylist edge values
n1 = normalize_relpath(".env")
n2 = normalize_relpath("./x/./y")
hit_env = denylist_hit(SafetyPolicy(denylist=(".env",)), ".env")
check("G/normalize-hidden-file-safe", n1 == ".env" and hit_env == ".env" and n2 == "x/y",
      f"normalize('.env')={n1!r}, deny hit={hit_env!r}, normalize('./x/./y')={n2!r}")

# ---------------------------------------------------------------- PROBE H: approval-required run: write queued, not executed; next gate applies
tmp = Path(tempfile.mkdtemp(prefix="probeH-"))
workspace, goal_id = prepare(tmp)
original = cli._build_model_client
cli._build_model_client = lambda: FakeModelClient(
    responses=[tool_write("calculator.py", GOOD_SOLUTION), text_response("done iter0"),
               text_response("hold")])
try:
    code1, _ = cli_capture(workspace, ["run", "--goal", goal_id, "--variant", "cand",
                                       "--approval", "required", "--patience", "1"])
finally:
    cli._build_model_client = original
queued_file = workspace / "calculator.py"
still_broken = "NotImplementedError" in queued_file.read_text(encoding="utf-8")
store = Store(workspace / ".mloop" / "mloop.db")
pending = store.pending_approval_count(goal_id)
rows = store.list_approvals(goal_id=goal_id)
for row in rows:
    from mloop.approvals import decide
    decide(store, workspace / ".mloop", row["approval_id"], "approved")
store.close()
original = cli._build_model_client
cli._build_model_client = lambda: FakeModelClient(responses=[text_response("ok")] * 20)
try:
    code2, _ = cli_capture(workspace, ["run", "--goal", goal_id, "--variant", "cand",
                                       "--resume", "--patience", "1"])
finally:
    cli._build_model_client = original
applied_ok = "def add" in queued_file.read_text(encoding="utf-8") and "return a + b" in queued_file.read_text(encoding="utf-8")
check("H/approval-required-queue-then-apply",
      still_broken and pending >= 1 and code1 == 0 and applied_ok,
      f"run1 exit={code1} (write queued, file still broken={still_broken}, pending={pending}); "
      f"after approve + run2 exit={code2}, file applied={applied_ok}")

print("\n== summary ==")
for name, ok, _detail in RESULTS:
    print(f"{'REPRODUCED' if ok else 'NOT-SEEN':10s} {name}")
