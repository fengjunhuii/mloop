"""TTY-leg launcher: run mloop approve in the user's real console.

Usage (from tmp/tty-leg-m2a/):
    python approve_tool.py list
    python approve_tool.py show <approval_id>
    python approve_tool.py y <approval_id>      # allow once (real console required)
    python approve_tool.py n <approval_id>      # deny
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from mloop import cli

WS = Path(__file__).resolve().parent / "ws"


def main() -> int:
    os.chdir(WS)
    return cli.main(["approve"] + sys.argv[1:])


if __name__ == "__main__":
    raise SystemExit(main())
