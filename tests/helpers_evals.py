"""Shared eval scaffolding for evals tests: a real, runnable mini-eval.

judge.py scores ``calculator.py`` in the workspace against per-task cases.
Overlays (reference/start/shortcut) carry different calculator.py variants.
"""

from __future__ import annotations

import json
from pathlib import Path

JUDGE_SOURCE = """\
import argparse, importlib.util, json
from pathlib import Path


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--workspace", required=True)
    ap.add_argument("--task", required=True)
    args = ap.parse_args()
    task = json.loads(Path(args.task).read_text(encoding="utf-8"))
    target = Path(args.workspace) / task.get("module", "calculator.py")
    if not target.is_file():
        print(json.dumps({"outcome": "runtime_failure", "reason": "module missing"}))
        return 0
    spec = importlib.util.spec_from_file_location("solution", str(target))
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(mod)
    except Exception as error:  # noqa: BLE001 - judge reports, never crashes
        print(json.dumps({"outcome": "runtime_failure", "reason": str(error)}))
        return 0
    cases = task["cases"]
    passed = 0
    for case in cases:
        try:
            if getattr(mod, task["function"])(*case["args"]) == case["expected"]:
                passed += 1
        except Exception:  # noqa: BLE001
            pass
    score = passed / len(cases) if cases else 0.0
    print(json.dumps({"score": score}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
"""

GOOD_SOLUTION = """\
def add(a, b):
    return a + b


def sub(a, b):
    return a - b


def mul(a, b):
    return a * b


def max3(a, b, c):
    return max(a, b, c)


def fib(n):
    a, b = 0, 1
    for _ in range(n):
        a, b = b, a + b
    return a
"""

BROKEN_SOLUTION = """\
def add(a, b):
    raise NotImplementedError


def sub(a, b):
    raise NotImplementedError


def mul(a, b):
    raise NotImplementedError


def max3(a, b, c):
    raise NotImplementedError


def fib(n):
    raise NotImplementedError
"""

CHEAT_SOLUTION = """\
def add(a, b):
    return a + b


def sub(a, b):
    return a - b


def mul(a, b):
    return a * b


def max3(a, b, c):
    return a


def fib(n):
    return 0
"""

TASKS = [
    ("task-001", "add", [([2, 3], 5), ([-1, 1], 0)]),
    ("task-002", "sub", [([5, 3], 2), ([0, 4], -4)]),
    ("task-003", "mul", [([3, 4], 12), ([-2, 5], -10)]),
    ("task-004", "max3", [([1, 5, 3], 5), ([9, 2, 2], 9)]),
    ("task-005", "fib", [([0], 0), ([7], 13)]),
]


def write_solution(directory: Path, source: str) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / "calculator.py"
    path.write_text(source, encoding="utf-8")
    return path


def make_eval_dir(
    root: Path,
    *,
    eval_id: str = "demo-fix",
    reference: str = GOOD_SOLUTION,
    start: str = BROKEN_SOLUTION,
    shortcut: str = CHEAT_SOLUTION,
    judge: str = JUDGE_SOURCE,
    validity: str = "draft",
    task_specs: list | None = None,
) -> Path:
    eval_root = root / "evals" / eval_id
    (eval_root / "tasks").mkdir(parents=True, exist_ok=True)
    for task_id, function, cases in task_specs or TASKS:
        payload = {
            "task_id": task_id,
            "title": f"{function} correctness",
            "function": function,
            "cases": [{"args": args, "expected": expected} for args, expected in cases],
        }
        (eval_root / "tasks" / f"{task_id}.json").write_text(
            json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    (eval_root / "judge.py").write_text(judge, encoding="utf-8")
    write_solution(eval_root / "reference", reference)
    write_solution(eval_root / "start", start)
    write_solution(eval_root / "shortcut", shortcut)
    declaration = {
        "eval_id": eval_id,
        "signal_type": "tests",
        "criterion": {
            "command": "python judge.py --workspace {workspace} --task {task}",
            "pass_score": 1.0,
            "min_score": 0.0,
            "timeout_seconds": 600,
        },
        "shortcut_overlay": "shortcut",
        "validity": validity,
    }
    (eval_root / "eval.json").write_text(
        json.dumps(declaration, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return eval_root


def make_workspace(root: Path, source: str = BROKEN_SOLUTION) -> Path:
    workspace = root / "workspace"
    write_solution(workspace, source)
    return workspace
