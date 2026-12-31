"""One-off fixture builder (TASK-14): render tests/fixtures/demo-repo from
tests/helpers_evals.py content so the committed fixture stays byte-identical
to the mini-eval family used by the rest of the suite. Run once, output is data.
"""

import shutil
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tests"))

import helpers_evals as helpers  # noqa: E402

fixture = REPO / "tests" / "fixtures" / "demo-repo"
if fixture.exists():
    shutil.rmtree(fixture)

source = fixture / "eval-source"
(source / "tasks").mkdir(parents=True)
helpers.write_solution(source / "reference", helpers.GOOD_SOLUTION)
helpers.write_solution(source / "start", helpers.BROKEN_SOLUTION)
helpers.write_solution(source / "shortcut", helpers.CHEAT_SOLUTION)
(source / "judge.py").write_text(helpers.JUDGE_SOURCE, encoding="utf-8")
for task_id, function, cases in helpers.TASKS:
    payload = {
        "task_id": task_id,
        "title": f"{function} correctness",
        "function": function,
        "cases": [{"args": args, "expected": expected} for args, expected in cases],
    }
    import json

    (source / "tasks" / f"{task_id}.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
    )

# the demo workspace starts at the broken artifact (same bytes as the start overlay)
helpers.write_solution(fixture, helpers.BROKEN_SOLUTION)
print(f"fixture written to {fixture}")
