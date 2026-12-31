"""TASK-12 (AC-M2-8): six templates load; missing termination refuses with name (X13)."""

import json
from pathlib import Path

import pytest

from mloop.assets import (
    TEMPLATES_DIR,
    TemplateError,
    load_template,
    template_from_json,
    validate_template,
)

EXPECTED_SIX = (
    "optimize-loop",
    "auto-experiment",
    "data-analysis",
    "claim-verify",
    "daily-triage",
    "pr-babysitter",
)


def test_b1_all_six_templates_load() -> None:
    loaded = {template_id: load_template(template_id) for template_id in EXPECTED_SIX}
    assert set(loaded) == set(EXPECTED_SIX)
    assert sorted(TEMPLATES_DIR.glob("*.json")) != []
    for template_id, spec in loaded.items():
        assert spec.template_id == template_id
        assert spec.program.strip()
        assert spec.artifact_slot.strip()
        assert spec.signals, template_id
        assert spec.ledger.strip()
        assert spec.termination is not None and spec.termination.has_stop_condition(), template_id


def test_b2_removing_termination_refuses_with_element_name() -> None:
    """Table-driven X13: strip termination from each of the six JSON docs."""
    for template_id in EXPECTED_SIX:
        data = json.loads((TEMPLATES_DIR / f"{template_id}.json").read_text(encoding="utf-8"))
        data.pop("termination")
        with pytest.raises(TemplateError) as error:
            validate_template(template_from_json(data))
        assert "termination" in str(error.value), template_id
        assert "X13" in str(error.value), template_id


def test_b2_never_stop_variant_refused() -> None:
    """All-null termination (a NEVER STOP template, N4) refuses as well."""
    data = json.loads((TEMPLATES_DIR / "optimize-loop.json").read_text(encoding="utf-8"))
    data["termination"] = {"budget_rounds": None, "patience": None, "threshold": None, "dry": False}
    with pytest.raises(TemplateError):
        validate_template(template_from_json(data))


def test_b2_every_template_file_carries_termination() -> None:
    for template_id in EXPECTED_SIX:
        data = json.loads((TEMPLATES_DIR / f"{template_id}.json").read_text(encoding="utf-8"))
        assert "termination" in data, template_id


def test_b3_signal_semantics_survive_json(tmp_path: Path) -> None:
    data = {
        "template_id": "custom",
        "program": "p",
        "artifact_slot": "a",
        "signals": [{"name": "latency", "role": "metric", "direction": "down"}],
        "ledger": "l",
        "termination": {"budget_rounds": 4, "patience": None, "threshold": 0.9, "dry": False},
    }
    spec = validate_template(template_from_json(data))
    assert spec.signals[0].direction == "down"
    assert spec.termination is not None
    assert spec.termination.threshold == 0.9
    assert spec.termination.budget_rounds == 4
    with pytest.raises(TemplateError):
        validate_template(
            template_from_json({**data, "signals": [{"name": "x", "role": "boss"}]})
        )
