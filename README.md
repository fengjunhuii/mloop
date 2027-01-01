# MLoop

A measurable, verification-gated agent loop platform.

**MLoop** makes agent iteration trustworthy: every kept change carries eval
evidence, unattended runs are bounded (budget / termination / kill switch),
and every decision is reproducible.

- Status: **M3 board + host integration closing** (M0-M1 accepted; M2-M3 awaiting gate-2 review)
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
| M0 skeleton | repo + CI + ADR + zero-dep gate | 8e67f0f (⏳; AC-M0-2 CI leg blocked on GitHub billing) |
| M1 kernel + eval gate | loop kernel, wire adapters, eval freeze/compare, G1 | 1bff693 (✅ ratified 2027-01-01) |
| M2 control plane + assets | goal FSM, denylist, approvals, lease+heartbeat, kill switch, six templates, doctor | 0c82755 (⏳ gate-2 review) |
| M3 board + host integration | loopback read-only board, MCP server (3 read-only tools), calibration ledger, Claude Code plugin + Codex config (this commit) | (⏳ gate-2 review) |
