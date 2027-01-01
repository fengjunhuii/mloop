---
description: Drive the MLoop agent loop platform from Claude Code (read-only MCP tools + mloop CLI)
---

# MLoop

You are helping the user operate an MLoop workspace (a repo containing `.mloop/`).

## Read-only status (prefer MCP tools first)

- `should_run(goal_id)` — deterministic gate decision: kill switch / status / eval binding / pending approvals. Use it before any `mloop run` suggestion.
- `goal_status(goal_id)` — goal row, iteration count, best keep snapshot, calibration hit-rate.
- `ledger_tail(goal_id, n)` — the last n rows of the append-only run ledger.

These tools are read-only by contract (MLoop F6.3): never write state through them — writes exist only in the CLI below.

## CLI operations (the only write path)

Run `mloop ...` via Bash from the workspace root. Exit codes: 0 ok / 1 findings / 2 usage.

- Build evals: `mloop eval new|adopt|check|freeze|repair --reason <text>`
- Goals: `mloop goal new --title ... [--eval id] [--template optimize-loop]`, `list`, `show`, `pause|resume|unblock|archive|delete --yes`, `lease --force`
- Run iterations: `mloop run --goal <id> [--variant candidate] [--resume]` — refuse to run when `should_run` says no
- Compare: `mloop compare <goal> <variantA> <variantB> [--last]`
- Safety: `mloop halt` / `mloop unhalt` (kill switch), `mloop approve list|show|y|n` (decisions need a real TTY)
- Board: `mloop board` serves a read-only dashboard on http://127.0.0.1:7737

## Discipline

- Never edit files under `.mloop/` by hand (ledgers/evals/db are guard-validated write paths).
- Destructive commands (`goal delete`, `budget raise`, `eval freeze`) need `--yes` — ask the user first.
- If a run refuses (exit 2), report the refusal reason verbatim; do not bypass gates.
