"""Built-in optimize-loop template (spec F4.2, M1 carries one of six)."""

from __future__ import annotations

from mloop.assets import SignalSpec, TemplateSpec, TerminationPolicy

OPTIMIZE_LOOP = TemplateSpec(
    template_id="optimize-loop",
    program=(
        "Unattended optimization loop: per iteration propose a change to the artifact, "
        "execute it with graded-effect tools, score it against the bound frozen eval, "
        "then keep on improvement / revert on tie-or-worse (spec 4.1 step 5)."
    ),
    artifact_slot="the workspace files scored by the bound frozen eval (artifact under optimization)",
    signals=(
        SignalSpec(name="eval_gate", role="gate"),
        SignalSpec(name="eval_score", role="metric", direction="up"),
    ),
    ledger=".mloop/ledgers/<goal_id>/ledger.jsonl append-only; best_pointer is a write-time snapshot (F4.3)",
    termination=TerminationPolicy(patience=3, budget_rounds=8),
)
