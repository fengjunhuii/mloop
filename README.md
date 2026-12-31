# MLoop

A measurable, verification-gated agent loop platform.

**MLoop** makes agent iteration trustworthy: every kept change carries eval
evidence, unattended runs are bounded (budget / termination / kill switch),
and every decision is reproducible.

- Status: **M0 skeleton** (pre-alpha)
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
| M0 skeleton | repo + CI + ADR + zero-dep gate | (本提交) |
