"""AC-M0-4: runtime imports zero third-party modules."""

import json
import pathlib
import subprocess
import sys

_CODE = (
    "import sys, json; import mloop; "
    "print(json.dumps(sorted("
    "m for m in sys.modules "
    "if m.split('.')[0] not in sys.stdlib_module_names "
    "and not m.startswith('mloop') and m != '__main__')))"
)


def test_zero_runtime_third_party_imports() -> None:
    root = pathlib.Path(__file__).resolve().parents[1]
    src = root / "src"
    proc = subprocess.run(
        [sys.executable, "-c", _CODE],
        capture_output=True,
        text=True,
        check=True,
        env={"PYTHONPATH": str(src), "PYTHONUTF8": "1"},
    )
    third_party = json.loads(proc.stdout.strip().splitlines()[-1])
    assert third_party == [], f"runtime imports third-party modules: {third_party}"
