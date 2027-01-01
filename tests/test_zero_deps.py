"""AC-M0-4: runtime imports zero third-party modules.

M4 TASK-15 (AC-M4-15) widens the sentinel: every src/mloop submodule is
imported, not just the top-level package (whose __init__ only carries
__version__). Filter mechanics unchanged: fresh subprocess, replaced env
(so user-site .pth startup hooks cannot inject noise), stdlib_module_names
filter, __main__ excluded.
"""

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

_SCAN_CODE = """\
import importlib, json, pkgutil, sys
import mloop
stack, leaf_names = [mloop], []
while stack:
    pkg = stack.pop()
    for mod_info in pkgutil.iter_modules(pkg.__path__):
        full_name = pkg.__name__ + '.' + mod_info.name
        module = importlib.import_module(full_name)
        if mod_info.ispkg:
            stack.append(module)
        else:
            leaf_names.append(full_name)
print(json.dumps(sorted(
    m for m in sys.modules
    if m.split('.')[0] not in sys.stdlib_module_names
    and not m.startswith('mloop') and m != '__main__')))
"""


def _third_party_modules(code: str) -> list[str]:
    root = pathlib.Path(__file__).resolve().parents[1]
    src = root / "src"
    proc = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        check=True,
        env={"PYTHONPATH": str(src), "PYTHONUTF8": "1"},
    )
    return json.loads(proc.stdout.strip().splitlines()[-1])


def test_zero_runtime_third_party_imports() -> None:
    third_party = _third_party_modules(_CODE)
    assert third_party == [], f"runtime imports third-party modules: {third_party}"


def test_ac_m4_15_every_submodule_is_third_party_free() -> None:
    # mutation reasoning: a submodule gaining `import pytest` would land in
    # sys.modules, survive every filter clause, and fail this assertion.
    third_party = _third_party_modules(_SCAN_CODE)
    assert third_party == [], f"submodule imports third-party modules: {third_party}"
