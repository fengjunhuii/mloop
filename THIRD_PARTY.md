# Third-party assets registry

Runtime dependencies: **none** (enforced by `tests/test_zero_deps.py`).
Dev-only tooling (not shipped): pytest, ruff, mypy.

This file registers every third-party asset (code, templates, text) that enters
this repository. Entries record source, license, and pinned version/commit.

| Asset | Source | License | Pinned at | Entered |
|---|---|---|---|---|
| (none yet) | — | — | — | — |

Rules (docs/specs/mloop.md §4.4): any code-level reuse must (1) keep the original
LICENSE and copyright header, (2) be registered here, (3) be pinned to the
research-frozen commit or a newer tag. Reference repositories under the workspace
are read-only references and are never imported at runtime.
