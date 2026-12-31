"""TASK-13: five-element template spec, load validation, X13 refusal."""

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
from mloop.assets.optimize_loop import OPTIMIZE_LOOP


def test_b1_builtin_has_all_five_elements() -> None:
    spec = validate_template(OPTIMIZE_LOOP)
    assert spec.template_id == "optimize-loop"
    assert spec.program.strip()
    assert spec.artifact_slot.strip()
    assert spec.signals
    assert spec.ledger.strip()
    assert spec.termination is not None
    assert spec.termination.patience == 3
    assert spec.termination.budget_rounds == 8


def test_b2_load_builtin_by_id() -> None:
    assert load_template("optimize-loop") is OPTIMIZE_LOOP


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
            validate_template(replace(OPTIMIZE_LOOP, **fields))
        message = str(error.value)
        assert label in message
        assert "X13" in message


def test_b3_unknown_template_refused() -> None:
    with pytest.raises(TemplateError):
        load_template("no-such-template")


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
        termination=TerminationPolicy(),
    )
    validated = validate_template(dual)
    assert validated.signals[0].role == "gate"
    assert validated.signals[1].role == "metric"
    assert validated.signals[1].direction == "down"


def test_b4_invalid_signal_role_or_direction_refused() -> None:
    with pytest.raises(TemplateError):
        validate_template(replace(OPTIMIZE_LOOP, signals=(SignalSpec(name="x", role="guess"),)))
    with pytest.raises(TemplateError):
        validate_template(replace(OPTIMIZE_LOOP, signals=(SignalSpec(name="x", role="metric", direction="sideways"),)))
