"""TASK-13 (AC-M2-5): two concurrent `mloop run` processes - exactly one wins.

The children are released from a readiness barrier so their gate checks land
inside the same window, and the winner holds the lease across a real (offline
fake-provider) budget run. An attempt where the two processes never actually
overlapped in time is recorded as inconclusive and retried - a serialized
double start does not exercise the mutex; two processes whose iterations DID
overlap and both succeeded is what fails this test.
"""

import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent / "fixtures"))
sys.path.insert(0, str(Path(__file__).parent))

from helpers_evals import make_eval_dir
from mloop import cli

SRC = Path(__file__).parent.parent / "src"

ATTEMPTS = 3  # B2: stable across three rounds


def _run_in(cwd: Path, argv: list[str], monkeypatch, expect: int | None = None):
    monkeypatch.chdir(cwd)
    code = cli.main(argv)
    if expect is not None:
        assert code == expect
    return code


def _prepare(monkeypatch, tmp_path: Path, tag: str) -> tuple[Path, str]:
    workspace = tmp_path / f"repo-{tag}"
    workspace.mkdir()
    (workspace / "calculator.py").write_text("def add(a, b):\n    raise NotImplementedError\n", encoding="utf-8")
    source = make_eval_dir(tmp_path / f"evalsrc-{tag}")
    _run_in(workspace, ["init"], monkeypatch, 0)
    _run_in(workspace, ["eval", "new", "demo-fix", "--tasks-dir", str(source)], monkeypatch, 0)
    _run_in(workspace, ["eval", "check", "demo-fix"], monkeypatch, 0)
    _run_in(workspace, ["eval", "freeze", "demo-fix", "--yes"], monkeypatch, 0)
    _run_in(workspace, ["goal", "new", "--title", f"race {tag}", "--eval", "demo-fix",
                        "--budget-rounds", "2"], monkeypatch, 0)
    goal_id = _capture_goal(monkeypatch, workspace)
    return workspace, goal_id


def _capture_goal(monkeypatch, workspace: Path) -> str:
    import contextlib
    import io

    monkeypatch.chdir(workspace)
    buffer = io.StringIO()
    with contextlib.redirect_stdout(buffer):
        cli.main(["--json", "goal", "list"])
    return json.loads(buffer.getvalue())["goals"][0]["goal_id"]


LAUNCHER = """
import json, sys, time
from pathlib import Path

tag = sys.argv[1]
barrier_dir = Path(sys.argv[2])
goal_id = sys.argv[3]
log_path = Path(sys.argv[4])

# offline fake provider injected in-process (same mechanism as the G2 drills);
# the winner holds the lease across its whole budget run, so the loser's CAS
# lands inside the hold and the race is decided by the CAS, not by the scheduler
from fake_provider import FakeModelClient, text_response
from mloop import cli

model_calls: list[float] = []


class LoggingClient:
    def __init__(self) -> None:
        self.inner = FakeModelClient(
            responses=[text_response(f"iter {tag}-{i}") for i in range(40)]
        )

    def complete(self, request):
        model_calls.append(time.time())
        return self.inner.complete(request)


cli._build_model_client = lambda: LoggingClient()

(barrier_dir / f"ready-{tag}").touch()
deadline = time.time() + 60
while len(list(barrier_dir.glob("ready-*"))) < 2 and time.time() < deadline:
    time.sleep(0.005)

code = 1
try:
    code = cli.main(["run", "--goal", goal_id, "--variant", "candidate", "--patience", "99"])
finally:
    log_path.write_text(json.dumps({"model_calls": model_calls}), encoding="utf-8")
sys.exit(code)
"""


def _spawn(workspace: Path, goal_id: str, barrier_dir: Path, log_dir: Path, tag: str) -> subprocess.Popen:
    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join([str(SRC), str(Path(__file__).parent / "fixtures")])
    return subprocess.Popen(
        [sys.executable, "-c", LAUNCHER, tag, str(barrier_dir), goal_id,
         str(log_dir / f"trace-{tag}.json")],
        cwd=workspace,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )


def _interval(trace_path: Path) -> tuple[float, float] | None:
    if not trace_path.exists():
        return None
    calls = json.loads(trace_path.read_text(encoding="utf-8"))["model_calls"]
    return (min(calls), max(calls)) if calls else None


def _overlapped(a: tuple[float, float], b: tuple[float, float]) -> bool:
    return a[0] <= b[1] and b[0] <= a[1]


def test_b1_double_start_exactly_one_wins(tmp_path: Path, monkeypatch) -> None:
    """AC-M2-5: same goal, two processes racing - one exit 0, one exit 2 lease."""
    decisive = 0
    for attempt in range(ATTEMPTS):
        workspace, goal_id = _prepare(monkeypatch, tmp_path, f"a{attempt}")
        barrier_dir = tmp_path / f"barrier-a{attempt}"
        barrier_dir.mkdir()
        log_dir = tmp_path / f"trace-a{attempt}"
        log_dir.mkdir()
        first = _spawn(workspace, goal_id, barrier_dir, log_dir, "0")
        second = _spawn(workspace, goal_id, barrier_dir, log_dir, "1")
        deadline = time.time() + 120
        while (first.poll() is None or second.poll() is None) and time.time() < deadline:
            time.sleep(0.2)
        assert first.poll() is not None and second.poll() is not None, "both runs must exit"
        codes = sorted([first.returncode, second.returncode])
        if codes != [0, 2]:
            loser = first if first.returncode == 2 else second
            stderr = (loser.stderr.read() or b"").decode("utf-8", "replace")
            winner_trace = _interval(log_dir / "trace-0.json")
            loser_trace = _interval(log_dir / "trace-1.json")
            if codes == [0, 0] and winner_trace and loser_trace \
                    and not _overlapped(winner_trace, loser_trace):
                continue  # serialized by the scheduler - never touched the mutex
            pytest.fail(
                f"attempt {attempt}: codes {codes}; winner={winner_trace} "
                f"loser={loser_trace}; loser stderr={stderr!r}"
            )
        loser = first if first.returncode == 2 else second
        stderr = (loser.stderr.read() or b"").decode("utf-8", "replace")
        assert "lease" in stderr, f"attempt {attempt}: loser stderr was {stderr!r}"
        decisive += 1
    assert decisive >= 1, "race never overlapped; the mutex was never exercised"


# ---------------------------------------------------------------- lease renewal (R-A finding 3, M2 first fix)

def _goal(store, goal_id: str = "hb-goal") -> None:
    store.insert_goal({"goal_id": goal_id, "title": "heartbeat", "eval_id": "demo"})


def test_lease_heartbeat_keeps_long_run_alive(tmp_path) -> None:
    from mloop.goals import LeaseHeartbeat
    from mloop.storage import Store

    db = tmp_path / "mloop.db"
    store = Store(db)
    try:
        _goal(store)
        assert store.acquire_lease("hb-goal", "run:1:1", ttl_seconds=1) is True
        beat = LeaseHeartbeat(db, "hb-goal", "run:1:1", ttl_seconds=1, interval=0.2)
        beat.start()
        time.sleep(2.5)  # 2.5 TTLs without renewal would expire the lease
        try:
            assert beat.lost is False
            row = store.get_goal("hb-goal")
            assert row["lease_owner"] == "run:1:1"
            assert store.acquire_lease("hb-goal", "run:2:2", ttl_seconds=1) is False
        finally:
            beat.stop()
        # heartbeat stopped: an in-flight renewal can extend the lease up to
        # one interval past stop(), so poll for expiry instead of a fixed sleep
        deadline = time.time() + 5
        acquired = False
        while time.time() < deadline:
            time.sleep(0.3)
            if store.acquire_lease("hb-goal", "run:2:2", ttl_seconds=1) is True:
                acquired = True
                break
        assert acquired, "lease must expire normally once the heartbeat is stopped"
    finally:
        store.close()


def test_lease_heartbeat_detects_forced_takeover(tmp_path) -> None:
    from mloop.goals import LeaseHeartbeat
    from mloop.storage import Store

    db = tmp_path / "mloop.db"
    store = Store(db)
    try:
        _goal(store)
        assert store.acquire_lease("hb-goal", "run:1:1", ttl_seconds=600) is True
        beat = LeaseHeartbeat(db, "hb-goal", "run:1:1", ttl_seconds=600, interval=0.1)
        beat.start()
        assert store.force_lease("hb-goal", owner="forced:1", ttl_seconds=600) is True
        deadline = time.time() + 5
        while not beat.lost and time.time() < deadline:
            time.sleep(0.05)
        assert beat.lost is True, "heartbeat never noticed the force takeover"
        beat.stop()
    finally:
        store.close()


def test_renew_lease_owner_cas_semantics(tmp_path) -> None:
    from mloop.storage import Store

    store = Store(tmp_path / "mloop.db")
    try:
        _goal(store, "cas-goal")
        assert store.renew_lease("cas-goal", "nobody", ttl_seconds=600) is False
        assert store.acquire_lease("cas-goal", "run:1:1", ttl_seconds=1) is True
        assert store.renew_lease("cas-goal", "run:1:1", ttl_seconds=600) is True
        assert store.get_goal("cas-goal")["lease_until"] > int(time.time()) + 500
        assert store.acquire_lease("cas-goal", "run:2:2", ttl_seconds=600) is False
        assert store.renew_lease("cas-goal", "run:2:2", ttl_seconds=600) is False
        assert store.get_goal("cas-goal")["lease_owner"] == "run:1:1"
    finally:
        store.close()


# ---------------------------------------------------------------- heartbeat store-init hardening (AC-M4-2)

def test_heartbeat_store_init_failure_sets_lost_and_writes_audit(tmp_path, monkeypatch) -> None:
    # R-A-3 / AC-M4-2: Store construction used to sit outside any retry - a
    # transient lock family lasting past one attempt killed the heartbeat
    # thread silently and ``lost`` never flipped. Exhaustion must be honest:
    # lost flips (the run-side poll reads exactly this flag) and an audit row
    # lands with reason=heartbeat_store_init.
    import sqlite3

    from mloop import goals as goals_module
    from mloop.goals import LeaseHeartbeat

    mloop_dir = tmp_path / ".mloop"
    mloop_dir.mkdir()
    db_path = mloop_dir / "mloop.db"

    attempts: list[int] = []

    def failing_store(_path):
        attempts.append(1)
        raise sqlite3.OperationalError("database is locked (simulated AV hold)")

    monkeypatch.setattr(goals_module, "Store", failing_store)
    monkeypatch.setattr(goals_module.time, "sleep", lambda _s: None)  # no real backoff in-test

    beat = LeaseHeartbeat(db_path, "hb-goal", "run:1:1", interval=0.05)
    beat.start()
    beat.stop()  # joins the thread
    assert attempts, "Store construction must have been attempted"
    assert beat.lost is True, "store-init exhaustion must flip lost (run side observable)"
    rows = [
        json.loads(line)
        for line in (mloop_dir / "audit.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    hits = [
        row for row in rows
        if row.get("action") == "lease_lost" and row.get("reason") == "heartbeat_store_init"
    ]
    assert hits and hits[0]["goal_id"] == "hb-goal"


def test_heartbeat_store_init_retry_then_success_recovers(tmp_path, monkeypatch) -> None:
    # the retry loop must actually retry: a hold that clears on attempt 2 is
    # survived (no lost, no audit row, thread keeps renewing)
    import sqlite3

    from mloop import goals as goals_module
    from mloop.goals import LeaseHeartbeat
    from mloop.storage import Store

    db = tmp_path / "mloop.db"
    store = Store(db)
    try:
        _goal(store)
        assert store.acquire_lease("hb-goal", "run:1:1", ttl_seconds=600) is True
        real_store = goals_module.Store
        state = {"calls": 0}

        def flaky_store(path):
            state["calls"] += 1
            if state["calls"] == 1:
                raise sqlite3.OperationalError("transient hold, clears next attempt")
            return real_store(path)

        monkeypatch.setattr(goals_module, "Store", flaky_store)
        monkeypatch.setattr(goals_module.time, "sleep", lambda _s: None)
        beat = LeaseHeartbeat(db, "hb-goal", "run:1:1", ttl_seconds=600, interval=0.1)
        beat.start()
        deadline = time.time() + 5
        while time.time() < deadline and store.get_goal("hb-goal")["lease_until"] <= int(time.time()) + 500:
            time.sleep(0.05)
        beat.stop()
        assert state["calls"] >= 2, "second attempt must have happened"
        assert beat.lost is False, "a hold that clears within the retry window must not flip lost"
    finally:
        store.close()


def test_heartbeat_store_init_non_operational_error_also_sets_lost(tmp_path, monkeypatch) -> None:
    """M4 gate review R-A-2 residual: the retry loop must catch the whole
    failure family, not just OperationalError - StorageError (schema mismatch)
    or OSError (mkdir/disk) escaping the thread would be the same silent death
    AC-M4-2 exists to prevent."""
    from mloop import goals as goals_module
    from mloop.goals import LeaseHeartbeat
    from mloop.storage import StorageError

    mloop_dir = tmp_path / ".mloop"
    mloop_dir.mkdir()

    attempts: list[int] = []

    def failing_store(_path):
        attempts.append(1)
        raise StorageError("schema version mismatch (simulated mid-run corruption)")

    monkeypatch.setattr(goals_module, "Store", failing_store)
    monkeypatch.setattr(goals_module.time, "sleep", lambda _s: None)

    beat = LeaseHeartbeat(tmp_path / "mloop.db", "hb-os-goal", "run:1:1", interval=0.05)
    beat.start()
    beat.stop()
    assert len(attempts) >= 2, "non-operational failures must also be retried, not fatal on first"
    assert beat.lost is True
    rows = [
        json.loads(line)
        for line in (tmp_path / "audit.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    hits = [r for r in rows if r.get("action") == "lease_lost" and r.get("goal_id") == "hb-os-goal"]
    assert hits, "exhausted non-operational failure must land the honest audit row"
