r"""rw3 probe: reproduce the runner's verdict parse on (a) the on-disk a1 verdict
and (b) a copy whose AC-table first column is normalized to bare AC-n.

Root cause under test: autopilot.parse_verdict uses AC_ID_RE.fullmatch(cells[0])
(AC_ID_RE = AC-?\d+), so a first cell like "AC-1(AC-M2-1 ...)" is not a
fullmatch and the whole table row is skipped; with 0 recognized rows,
Verdict.passed is False even when the verdict body says PASS 10/10.
"""
import importlib.util
import pathlib
import re
import shutil
import sys
import tempfile

SKILLS_SCRIPTS = pathlib.Path(r"C:/Users/27833/.claude/skills/dev-autopilot/scripts")
VERDICT = pathlib.Path(r"C:/fengjunhuii/mloop/mloop/docs/phases/phase_03_verdict.md")

sys.path.insert(0, str(SKILLS_SCRIPTS))
spec = importlib.util.spec_from_file_location("autopilot", SKILLS_SCRIPTS / "autopilot.py")
ap = importlib.util.module_from_spec(spec)
sys.modules["autopilot"] = ap
spec.loader.exec_module(ap)

def show(tag: str, v) -> None:
    if v is None:
        print(f"{tag}: parse_verdict -> None (invalid)")
        return
    rows = ", ".join(f"{aid}={res}" for aid, res, _, _ in v.ac)
    print(f"{tag}: conclusion={v.conclusion} ac_total={v.ac_total} recognized_rows={len(v.ac)} "
          f"passed={v.passed}")
    print(f"{tag}: rows[{rows}]")

print(f"probe target: {VERDICT}")
show("A current", ap.parse_verdict(VERDICT))

normalized = pathlib.Path(tempfile.gettempdir()) / "phase_03_verdict_rw3-normalized.md"
text = VERDICT.read_text(encoding="utf-8")
out_lines = []
n_changed = 0
for line in text.splitlines():
    stripped = line.lstrip()
    if stripped.startswith("|") and not stripped.startswith("| AC |") and not set(stripped) <= set("|- "):
        cells = line.strip().strip("|").split("|")
        if len(cells) >= 2 and re.fullmatch(r"AC-?\d+\(.+\)", cells[0].strip()):
            cells[0] = cells[0].strip()[: cells[0].strip().index("(")]
            n_changed += 1
            line = "| " + " | ".join(c.strip() for c in cells) + " |"
    out_lines.append(line)
normalized.write_text("\n".join(out_lines) + "\n", encoding="utf-8")
print(f"B normalized copy: {normalized} (first cells rewritten: {n_changed})")
show("B normalized", ap.parse_verdict(normalized))
