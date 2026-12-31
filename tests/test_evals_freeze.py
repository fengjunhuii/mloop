"""TASK-8 B4-B5: freeze digest, tamper detection, controlled repair (AC-M1-4)."""

import json

import pytest

from helpers_evals import make_eval_dir
from mloop.evals.freeze import (
    compute_digest,
    detect_tampering,
    freeze,
    mark_invalid,
    repair,
    require_usable,
)
from mloop.evals.model import EvalStateError, load_eval


def _valid_eval(tmp_path):
    eval_root = make_eval_dir(tmp_path, validity="valid")
    return load_eval(eval_root), eval_root


def test_b4_freeze_requires_valid_state(tmp_path) -> None:
    eval_root = make_eval_dir(tmp_path, validity="draft")
    eval_obj = load_eval(eval_root)
    with pytest.raises(EvalStateError, match="validity=valid"):
        freeze(eval_obj, eval_root)


def test_b4_freeze_sets_digest_and_frozen_at(tmp_path) -> None:
    eval_obj, eval_root = _valid_eval(tmp_path)
    frozen = freeze(eval_obj, eval_root, now=1700000000)
    assert frozen.validity == "frozen"
    assert frozen.frozen_at == 1700000000
    assert len(frozen.freeze_digest) == 64
    reloaded = load_eval(eval_root)
    assert reloaded.freeze_digest == frozen.freeze_digest


def test_b4_frozen_then_task_file_tamper_detected(tmp_path) -> None:
    eval_obj, eval_root = _valid_eval(tmp_path)
    freeze(eval_obj, eval_root)
    task_file = eval_root / "tasks" / "task-001.json"
    original = task_file.read_bytes()
    task_file.write_bytes(original + b" ")
    assert detect_tampering(eval_obj, eval_root) is True
    with pytest.raises(EvalStateError, match="X5"):
        require_usable(eval_obj, eval_root)
    reloaded = load_eval(eval_root)
    assert reloaded.validity == "invalid"  # auto-marked by the gate


def test_b4_frozen_criterion_threshold_tamper_detected(tmp_path) -> None:
    eval_obj, eval_root = _valid_eval(tmp_path)
    freeze(eval_obj, eval_root)
    declaration = json.loads((eval_root / "eval.json").read_text(encoding="utf-8"))
    declaration["criterion"]["pass_score"] = 0.1  # threshold tamper
    (eval_root / "eval.json").write_text(json.dumps(declaration), encoding="utf-8")
    assert detect_tampering(eval_obj, eval_root) is True


def test_b4_untouched_frozen_eval_stays_usable(tmp_path) -> None:
    eval_obj, eval_root = _valid_eval(tmp_path)
    freeze(eval_obj, eval_root)
    require_usable(eval_obj, eval_root)  # must not raise
    assert detect_tampering(eval_obj, eval_root) is False


def test_b4_digest_is_stable_and_covers_all_content(tmp_path) -> None:
    _eval_obj, eval_root = _valid_eval(tmp_path)
    digest_one = compute_digest(eval_root)
    digest_two = compute_digest(eval_root)
    assert digest_one == digest_two
    judge = eval_root / "judge.py"
    judge.write_text(judge.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    assert compute_digest(eval_root) != digest_one


def test_b5_repair_requires_reason(tmp_path) -> None:
    eval_obj, eval_root = _valid_eval(tmp_path)
    freeze(eval_obj, eval_root)
    mark_invalid(eval_obj, eval_root)
    with pytest.raises(EvalStateError, match="reason"):
        repair(eval_obj, eval_root, "   ")


def test_b5_repair_only_applies_to_invalid(tmp_path) -> None:
    eval_obj, eval_root = _valid_eval(tmp_path)
    freeze(eval_obj, eval_root)
    with pytest.raises(EvalStateError, match="invalid"):
        repair(eval_obj, eval_root, "not invalid yet")


def test_b5_controlled_repair_restores_valid_then_refreezes(tmp_path) -> None:
    eval_obj, eval_root = _valid_eval(tmp_path)
    freeze(eval_obj, eval_root)
    (eval_root / "tasks" / "task-002.json").write_text("{} broken content", encoding="utf-8")
    with pytest.raises(EvalStateError, match="X5"):
        require_usable(eval_obj, eval_root)  # tamper gate fires
    assert eval_obj.validity == "invalid"
    repaired = repair(eval_obj, eval_root, "task-002 was corrupted by editor; restored from template")
    assert repaired.validity == "valid"
    assert repaired.repair_reason.endswith("restored from template")
    assert repaired.freeze_digest is None  # stale digest cleared
    # content still broken -> checks would fail; fix it, then refreeze works
    (eval_root / "tasks" / "task-002.json").write_text(
        json.dumps(
            {
                "task_id": "task-002",
                "function": "sub",
                "cases": [{"args": [5, 3], "expected": 2}, {"args": [0, 4], "expected": -4}],
            }
        ),
        encoding="utf-8",
    )
    refrozen = freeze(repaired, eval_root)
    assert refrozen.validity == "frozen"
    require_usable(refrozen, eval_root)


def test_nested_eval_json_tamper_is_detected(tmp_path) -> None:
    # a planted tasks/eval.json must NOT be exempt from the digest: only the
    # top-level declaration is normalized away (post-freeze task-set extension
    # previously escaped detection because every file named eval.json was skipped)
    eval_obj, eval_root = _valid_eval(tmp_path)
    frozen = freeze(eval_obj, eval_root)
    require_usable(frozen, eval_root)
    assert frozen.validity == "frozen"

    planted = eval_root / "tasks" / "eval.json"
    planted.write_text('{"task_id": "sneaky"}', encoding="utf-8")
    assert detect_tampering(frozen, eval_root) is True
    with pytest.raises(EvalStateError, match="X5"):
        require_usable(frozen, eval_root)  # X5 fires
