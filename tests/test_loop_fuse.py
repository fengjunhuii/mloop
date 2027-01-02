"""AC-M6-2: same-fingerprint tool-error fuse (TOOL_ERROR_FUSE_LIMIT=3).

Loop-level forms prove the counting/reset/trip semantics offline; the CLI-level
test proves the full crash-family chain (outcome/ledger/pause/exit).
"""

import io
import json
import shutil
import sys
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "fixtures"))

from fake_provider import FakeModelClient, text_response

from helpers_evals import make_eval_dir
from mloop import cli
from mloop.calibration import read_calibration
from mloop.llm.types import LLMResponse, StopReason
from mloop.loop import AgentLoop, FuseTrigger, LoopOutcome
from mloop.messages import Message, ToolCallPart
from mloop.storage import Store
from mloop.tools import ToolRegistry
from mloop.types import TokenUsage, ToolEffect, ToolSpec


def _tool_use_response(*calls: ToolCallPart) -> LLMResponse:
    return LLMResponse(
        parts=tuple(calls),
        stop_reason=StopReason.TOOL_USE,
        usage=TokenUsage(input_tokens=2 * len(calls), output_tokens=len(calls)),
    )


def _fuse_registry(messages: list[str]) -> tuple[ToolRegistry, dict[str, int]]:
    """A tool that raises RuntimeError with rotating messages + an echo tool."""
    counter = {"boom": 0, "echo": 0}
    registry = ToolRegistry()

    @registry.tool(ToolSpec(name="boom", effect=ToolEffect.READ_ONLY))
    def boom(arguments: dict) -> dict:
        counter["boom"] += 1
        raise RuntimeError(messages[(counter["boom"] - 1) % len(messages)])

    @registry.tool(ToolSpec(name="echo", effect=ToolEffect.READ_ONLY))
    def echo(arguments: dict) -> dict:
        counter["echo"] += 1
        return {"echo": arguments.get("value")}

    return registry, counter


def _boom_call(call_id: str) -> ToolCallPart:
    return ToolCallPart(id=call_id, name="boom", arguments={})


# --------------------------------------------- B1: three consecutive -> trip


def test_ac_m6_2_b1_three_consecutive_errors_trip_fuse() -> None:
    registry, counter = _fuse_registry(["disk full"])
    fake = FakeModelClient(
        responses=[
            _tool_use_response(_boom_call("f1"), _boom_call("f2"), _boom_call("f3")),
            text_response("never reached"),
        ]
    )
    try:
        AgentLoop(model=fake, dispatcher=registry.dispatcher()).run([Message.user("go")])
        raise AssertionError("FuseTrigger must propagate out of run()")
    except FuseTrigger as fuse:
        assert fuse.tool == "boom"
        assert fuse.consecutive == 3
        assert "tool error fuse: 3 consecutive identical errors from boom" in str(fuse)
    # envelope-all intact: every call of the tripping batch still dispatched
    assert counter["boom"] == 3
    # the fuse stopped the loop before the next model call
    assert len(fake.requests) == 1


def test_ac_m6_2_b1_fuse_counts_across_turns() -> None:
    registry, counter = _fuse_registry(["disk full"])
    fake = FakeModelClient(
        responses=[
            _tool_use_response(_boom_call("t1"), _boom_call("t2")),
            _tool_use_response(_boom_call("t3")),
            text_response("never reached"),
        ]
    )
    try:
        AgentLoop(model=fake, dispatcher=registry.dispatcher()).run([Message.user("go")])
        raise AssertionError("FuseTrigger must propagate out of run()")
    except FuseTrigger:
        pass
    assert counter["boom"] == 3
    assert len(fake.requests) == 2, "two model calls happened, the third never did"


# ------------------------------------------- B1: different errors reset


def test_ac_m6_2_b1_different_error_text_never_trips() -> None:
    registry, counter = _fuse_registry(["err alpha", "err beta", "err gamma"])
    fake = FakeModelClient(
        responses=[
            _tool_use_response(_boom_call("d1"), _boom_call("d2"), _boom_call("d3")),
            text_response("survived"),
        ]
    )
    result = AgentLoop(model=fake, dispatcher=registry.dispatcher()).run([Message.user("go")])
    assert result.outcome == LoopOutcome.COMPLETED
    assert counter["boom"] == 3
    assert len(fake.requests) == 2, "distinct fingerprints keep resetting the count"


def test_ac_m6_2_b1_whitespace_normalization_same_fingerprint() -> None:
    # "boom" / "boom\n" / "  boom  " collapse to the same fingerprint text
    registry, counter = _fuse_registry(["boom", "boom\n", "  boom  "])
    fake = FakeModelClient(
        responses=[
            _tool_use_response(_boom_call("w1"), _boom_call("w2"), _boom_call("w3")),
            text_response("never reached"),
        ]
    )
    try:
        AgentLoop(model=fake, dispatcher=registry.dispatcher()).run([Message.user("go")])
        raise AssertionError("whitespace-variant errors must share one fingerprint")
    except FuseTrigger:
        pass
    assert counter["boom"] == 3


# ------------------------------------------- B4: recovery inside threshold


def test_ac_m6_2_b4_success_between_errors_resets_count() -> None:
    registry, counter = _fuse_registry(["disk full"])
    fake = FakeModelClient(
        responses=[
            _tool_use_response(
                _boom_call("r1"), _boom_call("r2"),
                ToolCallPart(id="r3", name="echo", arguments={"value": 1}),
                _boom_call("r4"),
            ),
            text_response("recovered"),
        ]
    )
    result = AgentLoop(model=fake, dispatcher=registry.dispatcher()).run([Message.user("go")])
    assert result.outcome == LoopOutcome.COMPLETED
    assert counter["boom"] == 3 and counter["echo"] == 1
    assert len(fake.requests) == 2


# ------------------------------ B2: remaining batch still enveloped after trip


def test_ac_m6_2_b2_batch_after_threshold_still_dispatches_envelope_all() -> None:
    registry, counter = _fuse_registry(["disk full"])
    fake = FakeModelClient(
        responses=[
            _tool_use_response(
                _boom_call("e1"), _boom_call("e2"), _boom_call("e3"),
                ToolCallPart(id="e4", name="echo", arguments={"value": 7}),
            ),
            text_response("never reached"),
        ]
    )
    try:
        AgentLoop(model=fake, dispatcher=registry.dispatcher()).run([Message.user("go")])
        raise AssertionError("FuseTrigger must propagate out of run()")
    except FuseTrigger:
        pass
    # threshold hit on the 3rd error, yet the 4th call of the same batch still
    # dispatches normally (envelope-all semantics unchanged)
    assert counter["boom"] == 3 and counter["echo"] == 1


# ------------------------------------ CLI full chain: crash family + pause + exit


def _goal_for_fuse_run(monkeypatch, tmp_path: Path) -> tuple[Path, str]:
    workspace = tmp_path / "repo"
    workspace.mkdir()
    (workspace / "calculator.py").write_text(
        "def add(a, b):\n    raise NotImplementedError\n", encoding="utf-8"
    )
    source = make_eval_dir(tmp_path / "evalsrc")
    shutil.copy2(source / "eval.json", tmp_path / "decl.json")
    monkeypatch.chdir(workspace)
    assert cli.main(["init"]) == 0
    assert cli.main(["eval", "new", "demo-fix", "--tasks-dir", str(source)]) == 0
    assert cli.main(["eval", "check", "demo-fix"]) == 0
    assert cli.main(["eval", "freeze", "demo-fix", "--yes"]) == 0
    buffer = io.StringIO()
    with redirect_stdout(buffer):
        cli.main(["--json", "goal", "new", "--title", "fuse drill", "--eval", "demo-fix", "--budget-rounds", "3"])
    goal_id = json.loads(buffer.getvalue())["goal_id"]
    return workspace, goal_id


def test_ac_m6_2_cli_full_chain_fuse_crash_pause_exit(tmp_path, monkeypatch) -> None:
    workspace, goal_id = _goal_for_fuse_run(monkeypatch, tmp_path)
    protected = ".mloop/ledgers/probe/x.jsonl"
    batch = _tool_use_response(
        ToolCallPart(id="w1", name="write_file", arguments={"path": protected, "content": "x"}),
        ToolCallPart(id="w2", name="write_file", arguments={"path": protected, "content": "x"}),
        ToolCallPart(id="w3", name="write_file", arguments={"path": protected, "content": "x"}),
    )
    monkeypatch.setattr(cli, "_build_model_client", lambda: FakeModelClient(responses=[batch]))

    buffer = io.StringIO()
    with redirect_stdout(buffer):
        code = cli.main(["--json", "run", "--goal", goal_id, "--variant", "baseline", "--patience", "2"])

    assert code == 2, "run exit code 2 = crash family"
    payload = json.loads(buffer.getvalue())
    assert payload["outcome"] == "crash"
    assert payload["iterations"] == 1
    row = payload["ledger"][0]
    assert row["decision"] == "crash"
    assert "tool error fuse: 3 consecutive identical errors from write_file" in row["change"]

    store = Store(workspace / ".mloop" / "mloop.db")
    try:
        goal = store.get_goal(goal_id)
        assert goal is not None
        assert goal["status"] == "paused"
        assert goal["pause_reason"] == "tool_error_fuse"
    finally:
        store.close()

    calibration = read_calibration(workspace / ".mloop", goal_id)
    assert calibration[-1]["realized"] == "crash", "fused iteration never scores"
    assert calibration[-1]["hit"] is None, "crash rows must not score calibration hit-rate"


def test_ac_m6_2_f1_to_f11_real_revert_calibration_and_token_accounting(tmp_path, monkeypatch) -> None:
    """Review regressions: real workspace file revert (F-11), calibration scoreable==0,
    and FuseTrigger token usage accounting driving budget_state=exhausted (F-5)."""
    workspace, goal_id = _goal_for_fuse_run(monkeypatch, tmp_path)
    original_src = (workspace / "calculator.py").read_text(encoding="utf-8")
    # Lower budget_tokens below the 2 turns' total usage (2*(20+10)=60 > 30)
    store = Store(workspace / ".mloop" / "mloop.db")
    try:
        store.update_goal(goal_id, budget_tokens=30)
    finally:
        store.close()

    heavy_usage = TokenUsage(input_tokens=20, output_tokens=10)
    turn1 = LLMResponse(
        parts=(
            ToolCallPart(id="w0", name="write_file", arguments={"path": "calculator.py", "content": "CORRUPTED\n"}),
            ToolCallPart(id="w1", name="write_file", arguments={"path": ".mloop/ledgers/probe/x.jsonl", "content": "x"}),
            ToolCallPart(id="w2", name="write_file", arguments={"path": ".mloop/ledgers/probe/x.jsonl", "content": "x"}),
        ),
        stop_reason=StopReason.TOOL_USE,
        usage=heavy_usage,
    )
    turn2 = LLMResponse(
        parts=(
            ToolCallPart(id="w3", name="write_file", arguments={"path": ".mloop/ledgers/probe/x.jsonl", "content": "x"}),
        ),
        stop_reason=StopReason.TOOL_USE,
        usage=heavy_usage,
    )
    monkeypatch.setattr(cli, "_build_model_client", lambda: FakeModelClient(responses=[turn1, turn2]))

    buffer = io.StringIO()
    with redirect_stdout(buffer):
        code = cli.main(["--json", "run", "--goal", goal_id, "--variant", "baseline", "--patience", "2"])

    assert code == 2
    payload = json.loads(buffer.getvalue())
    assert payload["outcome"] == "crash"
    # F-5: real tokens spent before fuse tripped must be accounted into budget_state
    assert payload["budget_state"] == "exhausted"
    # F-11: real workspace write before fuse tripped must be reverted by FileJournal
    assert (workspace / "calculator.py").read_text(encoding="utf-8") == original_src
    assert "reverted 1 file(s)" in payload["ledger"][0]["change"]

    # Calibration: crash row has hit=None and scoreable==0
    assert payload["calibration"]["scoreable"] == 0
    cal_rows = read_calibration(workspace / ".mloop", goal_id)
    assert cal_rows[-1]["realized"] == "crash"
    assert cal_rows[-1]["hit"] is None

    # Audit log records tool_error_fuse with error_type consumed (anti-pattern #8)
    audit_rows = [
        json.loads(line)
        for line in (workspace / ".mloop" / "audit.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    fuse_audits = [r for r in audit_rows if r.get("action") == "tool_error_fuse"]
    assert len(fuse_audits) == 1
    assert fuse_audits[0]["tool"] == "write_file"
    assert fuse_audits[0]["error_type"] == "GuardViolation"
    assert fuse_audits[0]["consecutive"] == 3

    store = Store(workspace / ".mloop" / "mloop.db")
    try:
        goal = store.get_goal(goal_id)
        assert goal is not None
        assert goal["budget_state"] == "exhausted"
        assert goal["status"] == "paused"
        assert goal["pause_reason"] == "tool_error_fuse"
    finally:
        store.close()


def test_ac_m6_2_fingerprint_200_char_truncation_and_tool_name_distinction() -> None:
    """Fingerprint collapses whitespace and truncates at 200 chars; distinct tool names reset."""
    prefix = "x" * 200
    counter = {"a": 0, "b": 0}
    registry = ToolRegistry()

    @registry.tool(ToolSpec(name="tool_a", effect=ToolEffect.READ_ONLY))
    def tool_a(arguments: dict) -> dict:
        counter["a"] += 1
        suffix = f" diff-{counter['a']}"
        raise RuntimeError(prefix + suffix)

    @registry.tool(ToolSpec(name="tool_b", effect=ToolEffect.READ_ONLY))
    def tool_b(arguments: dict) -> dict:
        counter["b"] += 1
        raise RuntimeError(prefix)

    # Same first 200 chars -> trips on 3rd call even when tails differ
    fake_trip = FakeModelClient(
        responses=[
            _tool_use_response(
                ToolCallPart(id="t1", name="tool_a", arguments={}),
                ToolCallPart(id="t2", name="tool_a", arguments={}),
                ToolCallPart(id="t3", name="tool_a", arguments={}),
            ),
            text_response("never"),
        ]
    )
    try:
        AgentLoop(model=fake_trip, dispatcher=registry.dispatcher()).run([Message.user("go")])
        raise AssertionError("expected FuseTrigger when first 200 chars match")
    except FuseTrigger as fuse:
        assert fuse.tool == "tool_a"
        assert fuse.consecutive == 3
        assert fuse.usage.input_tokens == 6

    # Different tool name with identical error text resets the count
    fake_diff_tool = FakeModelClient(
        responses=[
            _tool_use_response(
                ToolCallPart(id="n1", name="tool_a", arguments={}),
                ToolCallPart(id="n2", name="tool_b", arguments={}),
                ToolCallPart(id="n3", name="tool_a", arguments={}),
            ),
            text_response("survived"),
        ]
    )
    res = AgentLoop(model=fake_diff_tool, dispatcher=registry.dispatcher()).run([Message.user("go")])
    assert res.outcome == LoopOutcome.COMPLETED

