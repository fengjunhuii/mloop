"""TASK-2 B1-B5 (AC-M2-6): safety.yaml denylist parse, match, write budget."""

import os

import pytest

from mloop.safety import (
    DEFAULT_MAX_FILES,
    DenylistViolation,
    SafetyConfigError,
    SafetyPolicy,
    WriteBudget,
    denylist_hit,
    enforce_write,
    load_safety,
    parse_safety_yaml,
)


def test_b1_parse_init_template_shape() -> None:
    text = """\
# MLoop hard denylist (F2.7). Path patterns, one per line.
denylist: []
max_files: 200
"""
    policy = parse_safety_yaml(text)
    assert policy.denylist == ()
    assert policy.max_files == 200


def test_b1_parse_patterns_and_comments() -> None:
    text = """\
# comment line
denylist:
  - "secrets/**"
  - .env
  - 'infra/prod/'
# trailing comment
max_files: 42
"""
    policy = parse_safety_yaml(text)
    assert policy.denylist == ("secrets/**", ".env", "infra/prod/")
    assert policy.max_files == 42


def test_b2_fnmatch_on_relative_path() -> None:
    policy = SafetyPolicy(denylist=("secrets/**", "*.pem", "infra/prod/"))
    assert denylist_hit(policy, "secrets/keys/api.key") == "secrets/**"
    assert denylist_hit(policy, "server.pem") == "*.pem"
    assert denylist_hit(policy, "infra/prod/deploy.py") == "infra/prod/"
    assert denylist_hit(policy, "src/main.py") is None


def test_b2_backslash_and_leading_dot_normalized() -> None:
    policy = SafetyPolicy(denylist=("secrets/**",))
    assert denylist_hit(policy, "secrets\\db\\cred.txt") == "secrets/**"
    assert denylist_hit(policy, "./secrets/a.txt") == "secrets/**"


@pytest.mark.skipif(os.name != "nt", reason="normcase case-folding is Windows semantics (D-13)")
def test_bare_directory_pattern_catches_case_variants_windows() -> None:
    # AC-M4-3 (R-A-3): the bare-directory first rule compared case-sensitively,
    # so on Windows (case-insensitive filesystem) a case variant walked right
    # past `secrets` - normcase semantics close that escape hatch.
    policy = SafetyPolicy(denylist=("secrets",))
    assert denylist_hit(policy, "SECRETS/token.txt") == "secrets"
    assert denylist_hit(policy, "Secrets/x") == "secrets"
    assert denylist_hit(policy, "secrets") == "secrets"
    assert denylist_hit(policy, "src/main.py") is None
    trailing = SafetyPolicy(denylist=("infra/prod/",))
    assert denylist_hit(trailing, "INFRA/PROD/deploy.py") == "infra/prod/"


@pytest.mark.skipif(os.name != "nt", reason="normcase case-folding is Windows semantics (D-13)")
def test_exact_pattern_catches_case_variant_file_windows() -> None:
    policy = SafetyPolicy(denylist=(".env",))
    assert denylist_hit(policy, ".ENV") == ".env"
    assert denylist_hit(policy, "src/main.py") is None



def test_b3_hit_raises_denylist_violation_named_x6a() -> None:
    policy = SafetyPolicy(denylist=(".env",))
    with pytest.raises(DenylistViolation) as error:
        enforce_write(policy, ".env")
    assert "X6a" in str(error.value)
    assert "cannot be approved past" in str(error.value)


def test_b3_traversal_refused_even_unlisted() -> None:
    from mloop.evals.guard import GuardViolation

    with pytest.raises(GuardViolation):
        enforce_write(SafetyPolicy(), "../outside.txt")


def test_b4_max_files_budget_enforced() -> None:
    budget = WriteBudget(max_files=2)
    enforce_write(SafetyPolicy(), "a.txt", budget)
    enforce_write(SafetyPolicy(), "b.txt", budget)
    with pytest.raises(DenylistViolation) as error:
        enforce_write(SafetyPolicy(), "c.txt", budget)
    assert "max_files" in str(error.value)
    # rewriting an already-written file is not a new file
    enforce_write(SafetyPolicy(), "a.txt", budget)


def test_b4_missing_safety_file_defaults() -> None:
    from pathlib import Path

    policy = load_safety(Path("nowhere") / ".mloop")
    assert policy.denylist == ()
    assert policy.max_files == DEFAULT_MAX_FILES


def test_b5_denial_is_pre_approval(tmp_path) -> None:
    """AC-M2-6 core: a denylisted write never reaches the approval queue."""
    from mloop.approvals import APPROVAL_ACTIONS
    from mloop.safety import SAFETY_FILE

    assert "write_file" in APPROVAL_ACTIONS
    (tmp_path / SAFETY_FILE).write_text("denylist:\n  - .env\nmax_files: 10\n", encoding="utf-8")
    policy = load_safety(tmp_path)
    with pytest.raises(DenylistViolation):
        enforce_write(policy, ".env")  # refused before any approval could be requested


# ---------------------------------------------------------------- F-09: strict parse (fail closed)


def test_f09_unknown_key_raises() -> None:
    with pytest.raises(SafetyConfigError, match="maxfiles"):
        parse_safety_yaml("denylist: []\nmaxfiles: 5\n")


def test_f09_bad_max_files_raises() -> None:
    with pytest.raises(SafetyConfigError, match="max_files"):
        parse_safety_yaml("max_files: notanumber\n")
    with pytest.raises(SafetyConfigError, match="max_files"):
        parse_safety_yaml("max_files: -3\n")


def test_f09_stray_list_item_raises() -> None:
    with pytest.raises(SafetyConfigError, match="outside a denylist"):
        parse_safety_yaml("- sneaky.txt\n")


def test_f09_junk_line_raises() -> None:
    with pytest.raises(SafetyConfigError, match="unrecognized"):
        parse_safety_yaml("denylist: []\nhello world\n")


def test_f09_flow_style_denylist_raises() -> None:
    with pytest.raises(SafetyConfigError, match="flow style"):
        parse_safety_yaml("denylist: [.env, secrets]\n")


def test_f09_quoted_hash_pattern_parses() -> None:
    """A '#' inside a quoted pattern is a literal, not a comment (F-09)."""
    policy = parse_safety_yaml('denylist:\n  - "drafts/#*"  # trailing comment\nmax_files: 7\n')
    assert policy.denylist == ("drafts/#*",)
    assert policy.max_files == 7


def test_f09_empty_flow_list_still_valid() -> None:
    """The init template's `denylist: []` form keeps parsing."""
    policy = parse_safety_yaml("denylist: []\nmax_files: 200\n")
    assert policy.denylist == ()
    assert policy.max_files == 200
