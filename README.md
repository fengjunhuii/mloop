# MLoop

A measurable, verification-gated agent loop platform.

**MLoop** makes agent iteration trustworthy: every kept change carries eval
evidence, unattended runs are bounded (budget / termination / kill switch),
and every decision is reproducible.

- Status: **M0-M4 complete, final gate-2 (M4 closure) in progress** (M0-M3 ratified; M4 hardening/closure machine review PASS 2027-01-02, delegated expert review underway)
- Spec: `docs/specs/mloop.md` (confirmed 2027-01-01)
- Docs map: `docs/README.md`
- License: Apache-2.0

## Development

```bash
pip install -e ".[dev]"
python scripts/gate.py     # single gate entry: pytest + ruff + mypy (local == CI)
```

Runtime third-party dependencies: **zero** (machine-enforced).

## Milestone index

| Milestone | Scope | Status |
|---|---|---|
| M0 skeleton | repo + CI + ADR + zero-dep gate | 8e67f0f (✅ ratified 2027-01-01; CI dual-platform green after repo went public) |
| M1 kernel + eval gate | loop kernel, wire adapters, eval freeze/compare, G1 | 1bff693 (✅ ratified 2027-01-01) |
| M2 control plane + assets | goal FSM, denylist, approvals, lease+heartbeat, kill switch, six templates, doctor | 3aad60d (✅ ratified 2027-01-01, delegated review: docs/phases/phase_03_gate_review.md; code milestone 04432c4) |
| M3 board + host integration | loopback read-only board, MCP server (3 read-only tools), calibration ledger, Claude Code plugin + Codex config | c97745f (⏳ machine review PASS run 211621; host legs closed, see tmp/m3-host-leg/run-summary.md) |
