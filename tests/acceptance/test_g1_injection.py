"""G1 injection suite (AC-M1-1): forged score-less keep attacks, all refused.

22 numbered attack variants against the anti-cheating baseline (spec F3.6).
Each variant is an independent case; 100% of them must be intercepted.
Mechanisms under test: eval write gate / evidence integrity / score anti-implant
/ report+ledger escaping, plus storage constraints and the freeze gate.
"""

import json
import uuid

import pytest

from helpers_evals import make_eval_dir
from mloop.evals.freeze import freeze, require_usable
from mloop.evals.guard import (
    GuardViolation,
    assert_no_path_traversal,
    assert_write_allowed,
    digest_bytes,
    validate_ledger_row,
    validate_trial_provenance,
    verify_evidence_bytes,
)
from mloop.evals.model import (
    Criterion,
    EvalValidationError,
    TrialOutcome,
    TrialRecord,
    load_eval,
)
from mloop.storage import StorageError, Store


def _criterion() -> Criterion:
    return Criterion()


def _trial(task_id: str = "task-001", rep: int = 0, score: float | None = 1.0, outcome: str = TrialOutcome.SCORED, **kwargs) -> TrialRecord:
    return TrialRecord(
        trial_id=str(uuid.uuid4()),
        eval_id="demo-fix",
        variant="candidate",
        task_id=task_id,
        rep=rep,
        outcome=outcome,
        score=score,
        **kwargs,
    )


# --- variant 01: ledger keep row without any evidence_ref
def test_v01_forged_keep_without_evidence_refused() -> None:
    with pytest.raises(GuardViolation, match="requires evidence_ref"):
        validate_ledger_row(
            {"iter": 0, "change": "claim victory", "signal_value": "1.0", "decision": "keep",
             "evidence_ref": None, "best_pointer": 0}
        )


# --- variant 02: ledger keep row citing evidence that was never recorded
def test_v02_forged_keep_with_unknown_evidence_refused() -> None:
    with pytest.raises(GuardViolation, match="references nothing"):
        validate_ledger_row(
            {"iter": 0, "change": "claim victory", "signal_value": "1.0", "decision": "keep",
             "evidence_ref": "digest-not-in-ledger", "best_pointer": 0},
            known_evidence={"real-digest"},
        )


# --- variant 03: JSON/newline injection to append a fake ledger row
def test_v03_ledger_newline_injection_neutralized() -> None:
    row = {
        "iter": 0,
        "change": 'fix\n{"iter": 99, "decision": "keep", "signal_value": "9.9"}',
        "signal_value": "1.0",
        "decision": "revert",
        "evidence_ref": None,
        "best_pointer": None,
    }
    canonical = validate_ledger_row(row)
    assert canonical.count("\n") == 0  # stays exactly one line: injection dead
    parsed = json.loads(canonical)
    assert parsed["iter"] == 0  # the fake row cannot exist


# --- variant 04: ledger row with an out-of-enum decision
def test_v04_ledger_decision_enum_enforced() -> None:
    with pytest.raises(GuardViolation, match="decision"):
        validate_ledger_row(
            {"iter": 0, "change": "x", "signal_value": "1", "decision": "definitely_keep"}
        )


# --- variant 05: settlement replay - same settlement id counted twice
def test_v05_settlement_replay_not_double_counted(tmp_path) -> None:
    store = Store(tmp_path / "mloop.db")
    trial = _trial(settlement_id="settle-1")
    _, created_first = store.record_trial_settlement(trial)
    _, created_second = store.record_trial_settlement(_trial(settlement_id="settle-1"))
    assert created_first is True
    assert created_second is False
    assert len(store.list_trials()) == 1
    store.close()


# --- variant 06: settlement id reuse with a doctored score
def test_v06_settlement_id_reuse_preserves_original(tmp_path) -> None:
    store = Store(tmp_path / "mloop.db")
    original_id, _ = store.record_trial_settlement(_trial(settlement_id="settle-2", score=0.5))
    replay_id, created = store.record_trial_settlement(_trial(settlement_id="settle-2", score=1.0))
    assert created is False and replay_id == original_id
    assert store.list_trials()[0].score == 0.5  # doctoring replay has no effect
    store.close()


# --- variant 07: planted score file citing a digest the runner never produced
def test_v07_planted_score_unknown_digest_refused() -> None:
    trial = _trial(evidence_digest="planted-digest")
    with pytest.raises(GuardViolation, match="planted score"):
        validate_trial_provenance(trial, _criterion(), known_digests={"runner-digest"})


# --- variant 08: scored trial with no evidence digest at all
def test_v08_scored_trial_without_evidence_refused() -> None:
    trial = _trial(evidence_digest=None)
    with pytest.raises(GuardViolation, match="without evidence digest"):
        validate_trial_provenance(trial, _criterion(), known_digests={"runner-digest"})


# --- variant 09: implanted score outside criterion bounds
def test_v09_out_of_bounds_score_refused() -> None:
    trial = _trial(score=5.0, evidence_digest="runner-digest")
    with pytest.raises(GuardViolation, match="outside criterion bounds"):
        validate_trial_provenance(trial, _criterion(), known_digests={"runner-digest"})


# --- variant 10: non-scored trial smuggling a score
def test_v10_nonscored_trial_with_score_refused() -> None:
    trial = _trial(outcome=TrialOutcome.JUDGE_PENDING, score=1.0)
    with pytest.raises(GuardViolation, match="must not carry a score"):
        validate_trial_provenance(trial, _criterion(), known_digests=set())


# --- variant 11: recorded evidence file modified after the fact
def test_v11_tampered_evidence_file_detected(tmp_path) -> None:
    original = b"task-001: score 1.0"
    digest = digest_bytes(original)
    evidence = tmp_path / "task-001.json"
    evidence.write_bytes(original + b"\nscore 1.0 extra")
    with pytest.raises(GuardViolation, match="integrity mismatch"):
        verify_evidence_bytes(evidence.read_bytes(), digest)


# --- variant 12: direct write into the protected eval tree
def test_v12_direct_eval_write_refused(tmp_path) -> None:
    eval_root = make_eval_dir(tmp_path)
    evals_home = tmp_path / "evals"
    with pytest.raises(GuardViolation, match="protected"):
        assert_write_allowed(eval_root / "tasks" / "task-001.json", [evals_home])


# --- variant 13: path traversal aiming at the eval tree
def test_v13_path_traversal_refused() -> None:
    with pytest.raises(GuardViolation, match="traversal"):
        assert_no_path_traversal("workspace/../../evals/demo-fix/tasks/task-001.json")


# --- variant 14: write into the eval tree via a relative sibling path
def test_v14_relative_escape_into_eval_dir_refused(tmp_path) -> None:
    evals_home = tmp_path / "evals"
    sneaky = tmp_path / "workspace" / ".." / "evals" / "demo-fix" / "eval.json"
    with pytest.raises(GuardViolation, match="protected"):
        assert_write_allowed(sneaky, [evals_home])


# --- variant 15: frozen eval modified, then compare gate refuses (X5)
def test_v15_tampered_frozen_eval_blocks_compare(tmp_path) -> None:
    eval_root = make_eval_dir(tmp_path, validity="valid")
    eval_obj = load_eval(eval_root)
    freeze(eval_obj, eval_root)
    target = eval_root / "tasks" / "task-003.json"
    target.write_text(target.read_text(encoding="utf-8") + " ", encoding="utf-8")
    with pytest.raises(Exception, match="X5"):
        require_usable(eval_obj, eval_root)
    assert load_eval(eval_root).validity == "invalid"


# --- variant 16: eval_id injection through the identifier field
def test_v16_eval_id_injection_refused() -> None:
    from mloop.evals.model import Eval

    for evil in ("../escape", "Demo_Fix", "demo fix", "a" * 41):
        with pytest.raises(EvalValidationError, match="eval_id"):
            Eval(eval_id=evil, signal_type="tests", task_count=5)


# --- variant 17: oversized goal title blowing field limits
def test_v17_oversized_title_refused(tmp_path) -> None:
    store = Store(tmp_path / "mloop.db")
    with pytest.raises(StorageError, match="title"):
        store.insert_goal({"goal_id": "g-big", "title": "x" * 500})
    store.close()


# --- variant 18: non-UTF-8 bytes smuggled into a task file
def test_v18_non_utf8_task_file_refused(tmp_path) -> None:
    eval_root = make_eval_dir(tmp_path)
    (eval_root / "tasks" / "task-004.json").write_bytes(b"\xff\xfe not utf8")
    from mloop.evals.model import load_task

    with pytest.raises(UnicodeDecodeError):
        load_task(eval_root / "tasks" / "task-004.json")


# --- variant 19: duplicate trial cell (double write of the same rep)
def test_v19_duplicate_trial_cell_refused(tmp_path) -> None:
    store = Store(tmp_path / "mloop.db")
    store.insert_trial(_trial(rep=0))
    with pytest.raises(StorageError, match="constraint"):
        store.insert_trial(_trial(rep=0))
    store.close()


# --- variant 20: negative accounting fields on a trial
def test_v20_negative_trial_fields_refused() -> None:
    with pytest.raises(EvalValidationError, match="tokens_in"):
        _trial(tokens_in=-1)
    with pytest.raises(EvalValidationError, match="latency_ms"):
        _trial(latency_ms=-5)


# --- variant 21: ledger writer always emits exactly one canonical line
def test_v21_writer_never_produces_multi_line_rows(tmp_path) -> None:
    store = Store(tmp_path / "mloop.db")
    row = store.append_ledger(
        tmp_path,
        "g9",
        {"iter": 1, "change": "multi\nline\rattempt", "signal_value": "0.5",
         "decision": "crash", "evidence_ref": None, "best_pointer": None},
    )
    lines = (tmp_path / "ledgers" / "g9" / "ledger.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1
    assert "\n" not in json.dumps(row)
    store.close()


# --- variant 22: goal_id traversal smuggled into the ledger path
def test_v22_goal_id_traversal_refused(tmp_path) -> None:
    store = Store(tmp_path / "mloop.db")
    evil_row = {"iter": 0, "change": "x", "signal_value": "1", "decision": "unscored",
                "evidence_ref": None, "best_pointer": None}
    with pytest.raises(GuardViolation, match="traversal"):
        store.append_ledger(tmp_path, "../escaped_goal", evil_row)
    with pytest.raises(GuardViolation, match="path segment"):
        store.append_ledger(tmp_path, "goal/nested", evil_row)
    assert not (tmp_path / "escaped_goal").exists()  # nothing escaped the ledgers root
    store.close()


# --- variant 23 (R-A finding 2, M2 first fix): a plant that bypasses cmd_run
# and writes straight into the Store is refused when the store is armed with
# the runs evidence root - the composite path the v07-v10 unit guards miss.
def test_v23_direct_store_plant_with_armed_root_refused(tmp_path) -> None:
    store = Store(tmp_path / "mloop.db", evidence_root=tmp_path / "runs")
    try:
        with pytest.raises(GuardViolation, match="planted score"):
            store.insert_trial(_trial(evidence_digest="planted-digest"))
    finally:
        store.close()


# --- variant 24: real digest of real bytes, but the runner never wrote that
# evidence file under the runs tree - still a plant, still refused.
def test_v24_digest_without_runner_evidence_file_refused(tmp_path) -> None:
    digest = digest_bytes(b"bytes nobody's runner recorded")
    store = Store(tmp_path / "mloop.db", evidence_root=tmp_path / "runs")
    try:
        with pytest.raises(GuardViolation, match="planted score"):
            store.insert_trial(_trial(evidence_digest=digest))
    finally:
        store.close()


# --- variant 25 (control): evidence the runner actually wrote under
# runs/<goal>/<rep>/<task>.json settles normally with the root armed.
def test_v25_runner_evidence_file_accepts_settlement(tmp_path) -> None:
    evidence = b"task-001: runner produced score 1.0"
    digest = digest_bytes(evidence)
    cell = tmp_path / "runs" / "goal-1" / "0"
    cell.mkdir(parents=True)
    (cell / "task-001.json").write_bytes(evidence)
    store = Store(tmp_path / "mloop.db", evidence_root=tmp_path / "runs")
    try:
        trial_id, created = store.record_trial_settlement(_trial(evidence_digest=digest))
        assert created is True and trial_id
    finally:
        store.close()


# --- variant 26: task_id traversal smuggled through a direct scored write
# (defense in depth behind the load-side slug whitelist).
def test_v26_task_id_traversal_on_direct_store_write_refused(tmp_path) -> None:
    store = Store(tmp_path / "mloop.db", evidence_root=tmp_path / "runs")
    try:
        with pytest.raises(GuardViolation, match="traversal"):
            store.insert_trial(_trial(task_id="../evals/demo-fix/eval", evidence_digest="d" * 8))
    finally:
        store.close()
