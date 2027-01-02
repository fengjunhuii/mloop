"""AC-M6-3: judge parse-first - the verdict JSON on stdout is the single
source of truth, even when the judge process exits non-zero.

B1 forms: legal verdicts (score / runtime_failure / unscored) keep their
semantics under a non-zero exit. B2 form: anything the parser rejects folds
back into the `judge exit <code>` detail with the stderr summary (previous
behavior). B3: the exit-0 path is untouched (covered by the existing
test_evals_runner suite, byte-identical code path).
"""

from helpers_evals import make_eval_dir, make_workspace
from mloop.evals.model import TrialOutcome, load_eval, load_tasks
from mloop.evals.runner import EvalRunner


def _run(tmp_path, judge: str):
    eval_root = make_eval_dir(tmp_path, judge=judge)
    eval_obj = load_eval(eval_root)
    tasks = load_tasks(eval_root)
    runner = EvalRunner(eval_obj, eval_root, workspace=make_workspace(tmp_path))
    return runner.run_tasks(tasks, variant="candidate").results


# ------------------------------------------------ B1: verdict beats exit code


def test_ac_m6_3_b1_scored_verdict_survives_nonzero_exit(tmp_path) -> None:
    judge = (
        "import json, sys\n"
        "print(json.dumps({'score': 1.0}))\n"
        "print('wrapper cleanup failed', file=sys.stderr)\n"
        "raise SystemExit(3)\n"
    )
    results = _run(tmp_path, judge)
    assert all(r.outcome == TrialOutcome.SCORED for r in results)
    assert all(r.score == 1.0 for r in results)


def test_ac_m6_3_b1_runtime_failure_verdict_survives_nonzero_exit(tmp_path) -> None:
    judge = (
        "import json\n"
        "print(json.dumps({'outcome': 'runtime_failure', 'reason': 'solution segfault'}))\n"
        "raise SystemExit(1)\n"
    )
    results = _run(tmp_path, judge)
    assert all(r.outcome == TrialOutcome.RUNTIME_FAILURE for r in results)
    assert all("segfault" in r.detail for r in results)


def test_ac_m6_3_b1_unscored_verdict_survives_nonzero_exit(tmp_path) -> None:
    judge = (
        "import json\n"
        "print(json.dumps({'outcome': 'unscored', 'reason': 'no readable signal'}))\n"
        "raise SystemExit(2)\n"
    )
    results = _run(tmp_path, judge)
    assert all(r.outcome == TrialOutcome.UNSCORED for r in results)
    assert all("no readable signal" in r.detail for r in results)


# --------------------------------- B2: rejected stdout keeps the exit detail


def test_ac_m6_3_b2_nonzero_exit_without_verdict_keeps_exit_detail(tmp_path) -> None:
    judge = 'import sys\nprint("boom", file=sys.stderr)\nraise SystemExit(3)\n'
    results = _run(tmp_path, judge)
    assert all(r.outcome == TrialOutcome.EVALUATOR_ERROR for r in results)
    assert all(r.detail.startswith("judge exit 3") for r in results)
    assert all("boom" in r.detail for r in results)


def test_ac_m6_3_b2_nonzero_exit_with_unparsable_stdout_keeps_exit_detail(tmp_path) -> None:
    judge = "print('not json at all')\nraise SystemExit(7)\n"
    results = _run(tmp_path, judge)
    assert all(r.outcome == TrialOutcome.EVALUATOR_ERROR for r in results)
    assert all(r.detail.startswith("judge exit 7") for r in results)


def test_ac_m6_3_b2_implant_score_with_nonzero_exit_still_rejected(tmp_path) -> None:
    # out-of-bounds scores stay rejected under a non-zero exit: the parser's
    # EVALUATOR_ERROR folds into the exit detail (implant protection intact)
    judge = (
        "import json, sys\n"
        "print(json.dumps({'score': 5.0}))\n"
        "print('implant attempt', file=sys.stderr)\n"
        "raise SystemExit(3)\n"
    )
    results = _run(tmp_path, judge)
    assert all(r.outcome == TrialOutcome.EVALUATOR_ERROR for r in results)
    assert all(r.detail.startswith("judge exit 3") for r in results)
    assert all("implant" in r.detail for r in results)


def test_ac_m6_3_f8_implant_diagnostic_preserved_when_stderr_empty(tmp_path) -> None:
    """Review F-8: non-zero exit + out-of-bounds score + empty stderr keeps implant detail."""
    judge = "import json\nprint(json.dumps({'score': 5.0}))\nraise SystemExit(3)\n"
    results = _run(tmp_path, judge)
    assert all(r.outcome == TrialOutcome.EVALUATOR_ERROR for r in results)
    assert all(r.detail.startswith("judge exit 3") for r in results)
    assert all("implant" in r.detail for r in results)


def test_ac_m6_3_f4_bool_score_and_invalid_outcome_rejected(tmp_path) -> None:
    """Review F-4: JSON booleans are not numeric scores; unknown/evaluator_error outcomes never score."""
    cases = [
        ("import json\nprint(json.dumps({'outcome': 'scored', 'score': True}))\nraise SystemExit(2)\n", "judge exit 2"),
        ("import json\nprint(json.dumps({'score': False}))\n", "finite numeric score"),
        ("import json\nprint(json.dumps({'outcome': 'evaluator_error', 'score': 1.0, 'reason': 'bad'}))\nraise SystemExit(1)\n", "bad"),
        ("import json\nprint(json.dumps({'outcome': 'bogus', 'score': 1.0}))\nraise SystemExit(4)\n", "unknown judge outcome"),
    ]
    for judge, expected_fragment in cases:
        results = _run(tmp_path, judge)
        assert all(r.outcome == TrialOutcome.EVALUATOR_ERROR for r in results), expected_fragment
        assert all(expected_fragment in r.detail for r in results), (expected_fragment, results[0].detail)

