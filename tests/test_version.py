"""Single-source version discipline (lesson: rt version drift, research profile E-001/E-005)."""

import pathlib
import tomllib

import mloop


def test_version_matches_pyproject() -> None:
    pyproject = pathlib.Path(__file__).resolve().parents[1] / "pyproject.toml"
    declared = tomllib.loads(pyproject.read_text(encoding="utf-8"))["project"]["version"]
    assert mloop.__version__ == declared
