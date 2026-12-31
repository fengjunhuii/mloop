"""Freeze digest, tamper detection, controlled repair (TASK-8, ITEM-18; AC-M1-4).

The digest covers every file under the eval directory (tasks, judge, overlays
AND the eval.json declaration with its own freeze_digest field normalized
away), so any post-freeze byte change - including criterion thresholds - is
detectable. Invalid evals make scores unusable (X5); repair is the only way
back and demands a reason.
"""

from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

from mloop.evals.model import EVAL_FILE, Eval, EvalStateError


def _declaration_bytes(eval_root: Path) -> bytes:
    data = json.loads((eval_root / EVAL_FILE).read_text(encoding="utf-8"))
    data.pop("freeze_digest", None)  # the digest cannot cover itself
    return json.dumps(data, sort_keys=True, ensure_ascii=False).encode("utf-8")


def compute_digest(eval_root: Path) -> str:
    hasher = hashlib.sha256()
    declaration = Path(eval_root) / EVAL_FILE
    for path in sorted(Path(eval_root).rglob("*")):
        # only the TOP-LEVEL declaration is normalized away (its digest field);
        # any other file named eval.json (e.g. a planted tasks/eval.json) must
        # be covered, or post-freeze task-set extension escapes detection
        if not path.is_file() or path == declaration:
            continue
        hasher.update(path.relative_to(eval_root).as_posix().encode("utf-8"))
        hasher.update(b"\x00")
        hasher.update(path.read_bytes())
        hasher.update(b"\x00")
    hasher.update(_declaration_bytes(eval_root))
    return hasher.hexdigest()


def freeze(eval_obj: Eval, eval_root: Path, *, now: int | None = None) -> Eval:
    """draft/invalid evals cannot freeze; only valid ones (post checks) can."""
    if eval_obj.validity != "valid":
        raise EvalStateError(
            f"freeze requires validity=valid, got {eval_obj.validity!r} (run checks first)"
        )
    # write the frozen declaration first, then digest it: the digest covers the
    # frozen-shape eval.json (freeze_digest field normalized away), so the value
    # it is stored under stays byte-stable for later tamper detection
    eval_obj.validity = "frozen"
    eval_obj.frozen_at = int(now if now is not None else time.time())
    eval_obj.freeze_digest = None
    eval_obj.save(eval_root)
    eval_obj.freeze_digest = compute_digest(eval_root)
    eval_obj.save(eval_root)
    return eval_obj


def detect_tampering(eval_obj: Eval, eval_root: Path) -> bool:
    if eval_obj.freeze_digest is None:
        return False
    return compute_digest(eval_root) != eval_obj.freeze_digest


def mark_invalid(eval_obj: Eval, eval_root: Path) -> Eval:
    eval_obj.validity = "invalid"
    eval_obj.save(eval_root)
    return eval_obj


def require_usable(eval_obj: Eval, eval_root: Path) -> None:
    """Hard gate before run/compare: tampered or invalid evals are refused (X5)."""
    if eval_obj.validity == "frozen" and detect_tampering(eval_obj, eval_root):
        mark_invalid(eval_obj, eval_root)
        raise EvalStateError("frozen eval content changed; eval marked invalid, all scores void (X5)")
    if eval_obj.validity == "invalid":
        raise EvalStateError("eval is invalid; repair with 'mloop eval repair --reason' first (X5)")


def repair(eval_obj: Eval, eval_root: Path, reason: str) -> Eval:
    if not reason or not reason.strip():
        raise EvalStateError("repair requires a non-empty reason (--reason)")
    if eval_obj.validity != "invalid":
        raise EvalStateError(f"repair applies to invalid evals, got {eval_obj.validity!r}")
    eval_obj.repair_reason = reason.strip()
    eval_obj.validity = "valid"
    eval_obj.freeze_digest = None
    eval_obj.frozen_at = None
    eval_obj.save(eval_root)
    return eval_obj
