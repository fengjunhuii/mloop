---
name: mloop-loop
description: Operate MLoop verification-gated agent loops from a host agent — bind frozen evals, run gated iterations, read ledgers and calibration hit-rates, and close out with compare reports. Use when the user wants to run, inspect, or judge an mloop goal/eval loop, or asks about gate refusals, budgets, or the loop ledger.
---

# MLoop loop skill

MLoop runs propose→execute→score→keep/revert iterations against a frozen eval, with a
deterministic control plane. From a host agent, respect three boundaries:

1. **Read via MCP, write via CLI.** `should_run` / `goal_status` / `ledger_tail` are the
   only agent-facing tools and they are read-only. Every mutation (eval freeze, goal
   create, run, approve, halt) is an `mloop` CLI command — run it via the shell.
2. **The gates are the product.** If `should_run` returns false, surface the reason
   (kill switch, pending approvals, missing eval binding, wrong status) and stop. Never
   edit `.mloop/` internals to unblock a run; ledgers/evals are guard-validated.
3. **Judge with the ledger, not vibes.** For "did it work?" questions, read
   `goal_status` + `ledger_tail` and the calibration hit-rate; for "which variant?" run
   `mloop compare <goal> <A> <B>` and read the Wilson intervals from
   `.mloop/reports/<goal>/` (or the board at `mloop board`).

## Quick recipes

- Night optimization: `mloop eval check <id>` → `mloop goal new --eval <id> --template optimize-loop`
  → `should_run` → `mloop run --goal <id>` → morning: `mloop compare` + board.
- Guarded ops: template `daily-triage` starts report-only-friendly with a 1-round budget;
  keep `--approval required` for repo-mutating work.
- Trust check: `goal_status(...).calibration` shows whether the reviewer's predictions
  tracked reality (hit-rate over ≥5 scoreable iterations).
