"""TASK-13 (M1) / TASK-12 (M2 JSON migration): five elements, X13 refusal.

M2 moved templates from Python constants to JSON package data; the assertion
strength of the M1 suite is preserved (per-element refusal naming, X13 marker,
unknown-id refusal) and the loader surface is exercised instead of constants.
"""

from dataclasses import replace

import pytest

from mloop.assets import (
    SignalSpec,
    TemplateError,
    TemplateSpec,
    TerminationPolicy,
    load_template,
    validate_template,
)


def _optimize_loop() -> TemplateSpec:
    return load_template("optimize-loop")


def test_b1_builtin_has_all_five_elements() -> None:
    spec = _optimize_loop()
    assert spec.template_id == "optimize-loop"
    assert spec.program.strip()
    assert spec.artifact_slot.strip()
    assert spec.signals
    assert spec.ledger.strip()
    assert spec.termination is not None
    assert spec.termination.patience == 3
    assert spec.termination.budget_rounds == 8


def test_b2_load_builtin_by_id() -> None:
    assert _optimize_loop() == load_template("optimize-loop")
    assert _optimize_loop().template_id == "optimize-loop"


def test_b3_missing_element_refused_with_name() -> None:
    cases = [
        ({"program": ""}, "program"),
        ({"artifact_slot": ""}, "artifact slot"),
        ({"signals": ()}, "signal"),
        ({"ledger": ""}, "run ledger"),
        ({"termination": None}, "termination"),
    ]
    for fields, label in cases:
        with pytest.raises(TemplateError) as error:
            validate_template(replace(_optimize_loop(), **fields))
        message = str(error.value)
        assert label in message
        assert "X13" in message


def test_b3_never_stop_termination_refused() -> None:
    """A termination with no stop condition at all is NEVER STOP (N4) - refused."""
    with pytest.raises(TemplateError) as error:
        validate_template(
            replace(_optimize_loop(), termination=TerminationPolicy(None, None, None, False))
        )
    assert "termination" in str(error.value)


def test_b3_unknown_template_refused() -> None:
    with pytest.raises(TemplateError) as error:
        load_template("no-such-template")
    assert "optimize-loop" in str(error.value)  # available list is named


def test_b4_dual_signal_semantics_expressible() -> None:
    dual = TemplateSpec(
        template_id="dual-signal",
        program="run experiments",
        artifact_slot="report file",
        signals=(
            SignalSpec(name="tests_pass", role="gate"),
            SignalSpec(name="latency_ms", role="metric", direction="down"),
        ),
        ledger="ledger.jsonl",
        termination=TerminationPolicy(patience=3, budget_rounds=8),
    )
    validated = validate_template(dual)
    assert validated.signals[0].role == "gate"
    assert validated.signals[1].role == "metric"
    assert validated.signals[1].direction == "down"


def test_b4_invalid_signal_role_or_direction_refused() -> None:
    with pytest.raises(TemplateError):
        validate_template(replace(_optimize_loop(), signals=(SignalSpec(name="x", role="guess"),)))
    with pytest.raises(TemplateError):
        validate_template(
            replace(_optimize_loop(), signals=(SignalSpec(name="x", role="metric", direction="sideways"),))
        )
