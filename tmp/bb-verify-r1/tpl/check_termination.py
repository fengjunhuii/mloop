"""AC-M2-8 manual leg: copy each template JSON to a temp dir, strip `termination`,
and confirm the public load/validate entry refuses with the missing element name.

Operates only via the public API surface used by tests/test_template_m2.py.
"""
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src"))

from mloop.assets import (  # noqa: E402
    TEMPLATES_DIR,
    TemplateError,
    load_template,
    template_from_json,
    validate_template,
)

SIX = ("optimize-loop", "auto-experiment", "data-analysis",
       "claim-verify", "daily-triage", "pr-babysitter")

work = Path(__file__).resolve().parent / "copies"
work.mkdir(parents=True, exist_ok=True)

results = []
for tid in SIX:
    src = TEMPLATES_DIR / f"{tid}.json"
    shutil.copy2(src, work / f"{tid}.json")
    # 1) pristine copy loads via public entry
    spec = load_template(tid)
    assert spec.template_id == tid, tid
    # 2) strip termination from the copied doc, try to load
    data = json.loads((work / f"{tid}.json").read_text(encoding="utf-8"))
    assert "termination" in data, tid
    data.pop("termination")
    try:
        validate_template(template_from_json(data))
        results.append((tid, "LOADED-BAD"))
    except TemplateError as err:
        results.append((tid, f"REFUSED: {err}"))

for tid, outcome in results:
    print(f"{tid}: {outcome}")

ok = all(o.startswith("REFUSED") and "termination" in o and "X13" in o
         for _, o in results)
print("ALL-SIX-REFUSED-WITH-X13:", "YES" if ok else "NO")
raise SystemExit(0 if ok else 1)
