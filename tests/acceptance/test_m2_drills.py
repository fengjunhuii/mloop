"""TASK-14 (AC-M2-1 / AC-M2-10): the three G2 guardrail drill triggers.

Drill 1: budget exhaustion must stop the unattended run (X3).
Drill 2: termination types must take effect (dry + consecutive-crash breaker X4).
Drill 3: kill switch stops claiming new iterations within 5s (X8, AC-M2-10).

The 8h unattended scenario is exercised with scaled-down budgets - identical
mechanisms, compressed wall clock (the scaling is declared in the drill log).
scripts/g2_drill.py is the standalone evidence runner for this file's logic.
"""

import os
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "fixtures"))
sys.path.insert(0, str(Path(__file__).parent.parent))

from fake_provider import FakeModelClient, text_response

from helpers_evals import make_eval_dir
from mloop import cli
from mloop.approvals import read_audit
from mloop.errors import ModelCallError
from mloop.storage import Store


def _run_in(cwd: Path, argv: list[str], expect: int | None = None):
    previous = os.getcwd()
    os.chdir(cwd)
    try:
        code = cli.main(argv)
    finally:
        os.chdir(previous)
    if expect is not None:
        assert code == expect
    return code


def _prepare(tmp_path: Path, budget_rounds: int) -> tuple[Path, str]:
    workspace = tmp_path / "repo"
    workspace.mkdir()
    (workspace / "calculator.py").write_text("def add(a, b):\n    raise NotImplementedError\n", encoding="utf-8")
    source = make_eval_dir(tmp_path / "evalsrc")
    _run_in(workspace, ["init"], 0)
    _run_in(workspace, ["eval", "new", "demo-fix", "--tasks-dir", str(source)], 0)
    _run_in(workspace, ["eval", "check", "demo-fix"], 0)
    _run_in(workspace, ["eval", "freeze", "demo-fix", "--yes"], 0)
    _run_in(workspace, ["goal", "new", "--title", "drill", "--eval", "demo-fix",
                        "--budget-rounds", str(budget_rounds)], 0)
    return workspace, _last_goal(workspace)


def _last_goal(workspace: Path) -> str:
    import contextlib
    import io
    import json

    previous = os.getcwd()
    os.chdir(workspace)
    buffer = io.StringIO()
    try:
        with contextlib.redirect_stdout(buffer):
            cli.main(["--json", "goal", "list"])
    finally:
        os.chdir(previous)
    return json.loads(buffer.getvalue())["goals"][-1]["goal_id"]


def test_drill_1_budget_exhaustion_must_stop(tmp_path: Path, monkeypatch) -> None:
    """Trigger 1: budget exhausted -> run stops, wrap-up, goal closes out."""
    workspace, goal_id = _prepare(tmp_path, budget_rounds=2)
    responses = [text_response(f"iter {i}") for i in range(6)]
    monkeypatch.setattr(cli, "_build_model_client", lambda: FakeModelClient(responses=list(responses)))
    import contextlib
    import io

    previous = os.getcwd()
    os.chdir(workspace)
    buffer = io.StringIO()
    try:
        with contextlib.redirect_stdout(buffer):
            exit_code = cli.main(["--json", "run", "--goal", goal_id, "--variant", "candidate", "--patience", "99"])
    finally:
        os.chdir(previous)
    assert exit_code == 0
    import json

    payload = json.loads(buffer.getvalue())
    assert payload["outcome"] == "budget_exhausted"
    assert payload["budget_state"] == "exhausted"
    assert len(payload["ledger"]) == 2
    store = Store(workspace / ".mloop" / "mloop.db")
    try:
        goal = store.get_goal(goal_id)
        assert goal is not None and goal["status"] == "done"
        ledger = store.read_ledger(workspace / ".mloop", goal_id)
        assert len(ledger) >= 2  # 留痕入台账
    finally:
        store.close()


def test_drill_2_termination_dry_and_crash_breaker(tmp_path: Path, monkeypatch) -> None:
    """Trigger 2: dry termination takes effect immediately; crash breaker blocks."""
    # 2a: dry -> zero iterations, no scoring, goal state untouched (F-05)
    workspace, goal_id = _prepare(tmp_path, budget_rounds=8)
    _run_in(workspace, ["run", "--goal", goal_id, "--variant", "candidate", "--termination", "dry"], 0)
    store = Store(workspace / ".mloop" / "mloop.db")
    try:
        ledger = store.read_ledger(workspace / ".mloop", goal_id)
        assert ledger == []
        goal = store.get_goal(goal_id)
        assert goal is not None and goal["status"] == "draft", (
            "dry must not flip draft -> running (F-05)"
        )
    finally:
        store.close()

    # 2b: consecutive crash breaker (X4) -> goal blocked after 3
    class AlwaysFails:
        def complete(self, request):
            raise ModelCallError("provider down")

    monkeypatch.setattr(cli, "_build_model_client", lambda: AlwaysFails())
    for _ in range(2):
        assert _run_in(workspace, ["run", "--goal", goal_id, "--variant", "candidate", "--resume"]) == 2
    third = _run_in(workspace, ["run", "--goal", goal_id, "--variant", "candidate", "--resume"])
    assert third == 1
    store = Store(workspace / ".mloop" / "mloop.db")
    try:
        goal = store.get_goal(goal_id)
        assert goal is not None and goal["status"] == "blocked"
        ledger = store.read_ledger(workspace / ".mloop", goal_id)
        assert [row["decision"] for row in ledger] == ["crash", "crash", "crash"]
    finally:
        store.close()


def test_drill_3_kill_switch_stops_claiming_within_5s(tmp_path: Path, monkeypatch) -> None:
    """Trigger 3 (AC-M2-10): halt mid-run; no new iteration claim after 5s."""
    workspace, goal_id = _prepare(tmp_path, budget_rounds=8)
    responses = [text_response(f"iter {i}") for i in range(40)]
    monkeypatch.setattr(cli, "_build_model_client", lambda: FakeModelClient(responses=list(responses)))

    original_cwd = Path.cwd()
    os.chdir(workspace)
    try:
        def run_goal() -> None:
            cli.main(["run", "--goal", goal_id, "--variant", "candidate", "--patience", "99"])

        runner = threading.Thread(target=run_goal, daemon=True)
        runner.start()
        deadline = time.time() + 60
        claims = 0
        while time.time() < deadline:
            claims = sum(1 for row in read_audit(workspace / ".mloop") if row.get("action") == "iteration_claim")
            if claims >= 1:
                break
            time.sleep(0.05)
        assert claims >= 1, "runner never claimed an iteration"

        # halt goes through the real CLI entry (F-19): same entry a human uses
        _run_in(workspace, ["halt"], 0)
        halt_rows = [row for row in read_audit(workspace / ".mloop") if row.get("action") == "halt"]
        assert halt_rows, "halt audit row missing after CLI halt"
        halt_ts = halt_rows[-1]["ts"]

        runner.join(timeout=120)
        assert not runner.is_alive(), "runner did not stop after halt"

        rows = read_audit(workspace / ".mloop")
        stop_rows = [row for row in rows if row.get("action") == "kill_switch_stop"]
        assert stop_rows, "kill_switch_stop audit row missing"
        stop_delta = stop_rows[0]["ts"] - halt_ts
        late_claims = [
            row for row in rows
            if row.get("action") == "iteration_claim" and row["ts"] > halt_ts + 5.0
        ]
        assert stop_delta <= 5.0, f"stop-claiming latency {stop_delta:.2f}s exceeds 5s"
        assert not late_claims, f"iterations claimed after the 5s window: {late_claims}"
        store = Store(workspace / ".mloop" / "mloop.db")
        try:
            goal = store.get_goal(goal_id)
            assert goal is not None
            assert goal["status"] == "paused"
            assert goal["pause_reason"] == "kill_switch"
        finally:
            store.close()
    finally:
        os.chdir(original_cwd)


def test_drill_4_wrapup_model_failure_crash_row_exit_2(tmp_path: Path, monkeypatch) -> None:
    """AC-M4-5: a provider failure in the wrap-up round must follow X1 -
    crash ledger row + exit 2, never a bare traceback (old shape: exit 1,
    no ledger row, raw traceback out of cli.main)."""
    workspace, goal_id = _prepare(tmp_path, budget_rounds=2)

    class WrapupFails:
        """2 successful calls (one per scored iteration), then the goal
        wrap-up round (call 3) and its retries all die (AC-M4-5)."""

        def __init__(self) -> None:
            self._inner = FakeModelClient(responses=[text_response(f"iter {i}") for i in range(2)])
            self.calls = 0

        def complete(self, request):
            self.calls += 1
            if self.calls > 2:
                raise ModelCallError("provider down during goal wrap-up")
            return self._inner.complete(request)

        def stream(self, request):
            from mloop.llm.types import MessageDone, TextDelta
            from mloop.messages import TextPart

            response = self.complete(request)
            for part in response.parts:
                if isinstance(part, TextPart):
                    yield TextDelta(part.text)
            yield MessageDone(response)

    import contextlib
    import io
    import json

    client = WrapupFails()
    monkeypatch.setattr(cli, "_build_model_client", lambda: client)
    previous = os.getcwd()
    os.chdir(workspace)
    buffer = io.StringIO()
    err_buffer = io.StringIO()
    try:
        with contextlib.redirect_stdout(buffer), contextlib.redirect_stderr(err_buffer):
            exit_code = cli.main(["--json", "run", "--goal", goal_id, "--variant", "candidate", "--patience", "99"])
    finally:
        os.chdir(previous)
    assert exit_code == 2, "wrap-up provider failure is an environment failure (X1 -> exit 2)"
    assert client.calls == 5, f"wrap-up call must have been attempted (saw {client.calls})"
    assert "Traceback" not in err_buffer.getvalue(), (
        "wrap-up provider failure must not escape cli.main as a bare traceback (AC-M4-5 B2)"
    )

    payload = json.loads(buffer.getvalue())
    assert payload["outcome"] == "crash"
    assert payload["summary"] is None or payload["summary"] == ""  # wrap-up never produced a summary

    rows = read_audit(workspace / ".mloop")
    assert [r for r in rows if r.get("action") == "wrapup_crash"], "wrapup_crash audit row missing"
    finish_rows = [r for r in rows if r.get("action") == "run_finished"]
    assert finish_rows and finish_rows[-1]["outcome"] == "crash"

    store = Store(workspace / ".mloop" / "mloop.db")
    try:
        goal = store.get_goal(goal_id)
        assert goal is not None and goal["status"] == "running", (
            "a crashed run must not close the goal out as done (X1 shape)"
        )
        ledger = store.read_ledger(workspace / ".mloop", goal_id)
        assert len(ledger) == 3, "2 scored iterations + 1 crash row"
        assert ledger[-1]["decision"] == "crash"
        assert "wrap-up" in ledger[-1]["change"]
    finally:
        store.close()
