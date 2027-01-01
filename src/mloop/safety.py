"""Hard path denylist from ``.mloop/safety.yaml`` (F2.7, TASK-2; AC-M2-6).

The denylist is mechanical: a hit refuses the write outright and can never be
approved past (X6a) - approval only exists for dangerous actions that did NOT
hit the denylist (X6b). ``max_files`` caps how many files one run may write.

Standard-library only: the init template's YAML subset (a ``denylist:`` list
and scalar keys) is parsed by a purpose-built reader, not a YAML library.
"""

from __future__ import annotations

import fnmatch
import os
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath

from mloop.errors import MLoopError
from mloop.evals.guard import GuardViolation, assert_no_path_traversal

SAFETY_FILE = "safety.yaml"
DEFAULT_MAX_FILES = 200


class DenylistViolation(GuardViolation):
    """A hard-denylist hit (X6a): refusal is final, approval cannot override."""


class SafetyConfigError(MLoopError):
    """safety.yaml is malformed: fail closed instead of silently falling back."""


@dataclass(frozen=True)
class SafetyPolicy:
    """Parsed safety.yaml: path patterns + per-run write budget."""

    denylist: tuple[str, ...] = ()
    max_files: int = DEFAULT_MAX_FILES


def _strip_quotes(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
        return value[1:-1]
    return value


def _strip_inline_comment(line: str) -> str:
    """Drop a trailing comment while keeping '#' characters inside quotes."""
    quote: str | None = None
    for index, char in enumerate(line):
        if quote is not None:
            if char == quote:
                quote = None
        elif char in {"'", '"'}:
            quote = char
        elif char == "#":
            return line[:index]
    return line


def parse_safety_yaml(text: str) -> SafetyPolicy:
    """Parse the init-template YAML subset: comments, one list, scalar keys.

    Strictness (F-09 fail-closed): unknown keys, unparseable max_files values,
    stray list items, flow-style denylist values, and bare junk lines raise
    ``SafetyConfigError`` - a typoed safety config must never silently widen
    to the defaults.
    """
    denylist: list[str] = []
    max_files = DEFAULT_MAX_FILES
    current_list: list[str] | None = None
    for raw_line in text.splitlines():
        stripped_raw = raw_line.strip()
        if stripped_raw.startswith("#"):
            continue
        line = _strip_inline_comment(raw_line).rstrip()
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith("- "):
            if current_list is None:
                raise SafetyConfigError(
                    f"list item outside a denylist block: {stripped!r}"
                )
            item = _strip_quotes(stripped[2:])
            if not item:
                raise SafetyConfigError("empty denylist item")
            denylist.append(item)
            continue
        if ":" not in stripped:
            raise SafetyConfigError(f"unrecognized line in safety.yaml: {stripped!r}")
        key, _, value = stripped.partition(":")
        key = key.strip()
        value = value.strip()
        current_list = None
        if key == "denylist":
            if value == "":
                current_list = denylist
            elif value == "[]":
                pass  # explicit empty list (init template form)
            else:
                raise SafetyConfigError(
                    f"denylist flow style {value!r} unsupported; use one '- item' per line"
                )
        elif key == "max_files":
            try:
                max_files = int(value)
            except ValueError as error:
                raise SafetyConfigError(
                    f"max_files must be an integer, got {value!r}"
                ) from error
            if max_files < 0:
                raise SafetyConfigError(f"max_files must be >= 0, got {max_files}")
        else:
            raise SafetyConfigError(
                f"unknown safety.yaml key: {key!r} (known: denylist, max_files)"
            )
    return SafetyPolicy(denylist=tuple(denylist), max_files=max_files)


def load_safety(mloop_dir: Path) -> SafetyPolicy:
    """Missing file = empty denylist with the default budget (doctor warns)."""
    safety_file = Path(mloop_dir) / SAFETY_FILE
    if not safety_file.is_file():
        return SafetyPolicy()
    return parse_safety_yaml(safety_file.read_text(encoding="utf-8"))


def normalize_relpath(raw: str) -> str:
    """Forward-slash relative path safe for matching (rejects traversal)."""
    assert_no_path_traversal(raw)
    normalized = str(PurePosixPath(raw.replace("\\", "/")))
    return normalized.lstrip("./") if normalized.startswith("./") else normalized


def _normcase(value: str) -> str:
    """normcase semantics, kept forward-slash so prefix tests stay uniform.

    os.path.normcase is the native per-platform case folding: lowercase +
    native separators on Windows (the case-insensitive filesystem D-13 makes
    first-class), identity on POSIX (where names really are case-sensitive).
    The separator is folded back to "/" because normcase would otherwise mix
    separators inside one startswith() comparison.
    """
    return os.path.normcase(value).replace(os.sep, "/")


def denylist_hit(policy: SafetyPolicy, raw_path: str) -> str | None:
    """Return the matching pattern, or None when the path is not denied.

    A pattern that names a directory (with or without a trailing slash)
    denies everything under that directory; other patterns fnmatch against
    the relative path, with a basename fallback for bare suffix patterns.
    The directory/exact comparison runs in normcase semantics (AC-M4-3): a
    bare-directory pattern ``secrets`` must catch ``SECRETS/token.txt`` on
    Windows - normcase is chosen over explicit casefold because it encodes
    exactly the native filesystem's sensitivity instead of tightening POSIX
    behavior. fnmatch already applies normcase internally, so wildcard
    patterns keep their platform behavior unchanged.
    """
    rel = normalize_relpath(raw_path)
    for pattern in policy.denylist:
        pat = normalize_relpath(pattern)
        rel_nc = _normcase(rel)
        pat_nc = _normcase(pat)
        if rel_nc == pat_nc or rel_nc.startswith(pat_nc.rstrip("/") + "/"):
            return pattern
        if fnmatch.fnmatch(rel, pat):
            return pattern
        if "/" not in pat and fnmatch.fnmatch(PurePosixPath(rel).name, pat):
            return pattern
    return None


@dataclass
class WriteBudget:
    """Per-run cap on the number of files the loop may write (max_files)."""

    max_files: int = DEFAULT_MAX_FILES
    written: set[str] = field(default_factory=set)

    def enforce(self, rel_path: str) -> None:
        rel = normalize_relpath(rel_path)
        if rel in self.written:
            return
        if len(self.written) >= self.max_files:
            raise DenylistViolation(
                f"max_files budget exhausted ({self.max_files}); further writes refused"
            )
        self.written.add(rel)


def enforce_write(policy: SafetyPolicy, raw_path: str, budget: WriteBudget | None = None) -> str:
    """One gate for every repo-mutating write: denylist first, budget second."""
    hit = denylist_hit(policy, raw_path)
    if hit is not None:
        raise DenylistViolation(
            f"hard denylist hit: {raw_path!r} matches {hit!r} (X6a; cannot be approved past)"
        )
    if budget is not None:
        budget.enforce(raw_path)
    return normalize_relpath(raw_path)


__all__ = [
    "DEFAULT_MAX_FILES",
    "SAFETY_FILE",
    "DenylistViolation",
    "SafetyConfigError",
    "SafetyPolicy",
    "WriteBudget",
    "denylist_hit",
    "enforce_write",
    "load_safety",
    "normalize_relpath",
    "parse_safety_yaml",
]
