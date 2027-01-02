# MLoop

A measurable, verification-gated agent loop platform.

**MLoop** makes agent iteration trustworthy: every kept change carries eval
evidence, unattended runs are bounded (budget / termination / kill switch),
and every decision is reproducible.

- Status: **M0-M5 complete and ratified (v0.2.0 `63bfb3a`); M6 trust hardening package closed (`⏳` `a6c87d6`, pending machine review & ratification — see `docs/phases/phase_07_package.md`)**
- Spec: `docs/specs/mloop.md` (confirmed 2027-01-01)
- Docs map: `docs/README.md`
- Loop authoring rubric & custom templates: `docs/loop-authoring.md`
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
| M3 board + host integration | loopback read-only board, MCP server (3 read-only tools), calibration ledger, Claude Code plugin + Codex config | c97745f (✅ ratified 2027-01-01, delegated review: docs/phases/phase_04_gate_review.md; host legs closed, see tmp/m3-host-leg/run-summary.md) |
| M4 hardening + closure | budget/termination hardening, os.chdir clearance, judge sandbox groundwork, flaky ledger | 59a9890 (✅ ratified 2027-01-02, delegated review: docs/phases/phase_05_gate_review.md) |
| M5 final package | init four-question wizard, judge sandbox subset, board structure contract, MCP 2025-03-26 version set, AV isolation assessment | b5d0c44 (✅ ratified 2027-01-02 `c0f7ab6`, delegated review: docs/phases/phase_06_gate_review.md; v0.2.0 `63bfb3a`) |
| M6 trust hardening | duplicate tool_use normalization + wire dedup, tool-error fingerprint fuse, judge parse-first, four-level compare verdict, workspace custom templates + authoring rubric | a6c87d6 (⏳ closed 2027-01-02, docs/phases/phase_07_package.md; pending machine review & ratification) |
