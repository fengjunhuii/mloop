"""AC-M5-1: init four-question TTY wizard (TASK-1).

Two forms per spec: TTY asks (empty answer = recommended default) and
non-TTY stays silent with the byte-identical template. --yes skips; Ctrl+C/
EOF cancels with nothing written. Budget answers must land in the keys the
M4 consumer (load_run_defaults) actually reads.
"""

import io
import json
import sys
from contextlib import redirect_stdout
from pathlib import Path

from mloop import cli
from mloop.config import load_run_defaults


class _Tty(io.StringIO):
    def isatty(self) -> bool:
        return True


def _tty(monkeypatch, answers: list[str]) -> None:
    """Fake a TTY stdin; input() pops from answers (extra calls fail loudly)."""
    monkeypatch.setattr(sys, "stdin", _Tty(""))
    queue = list(answers)

    def fake_input(prompt: str = "") -> str:
        if not queue:
            raise AssertionError("unexpected extra input() call")
        return queue.pop(0)

    monkeypatch.setattr("builtins.input", fake_input)


def _no_input(monkeypatch) -> None:
    def forbidden(prompt: str = "") -> str:
        raise AssertionError("input() called where the wizard must stay silent")

    monkeypatch.setattr("builtins.input", forbidden)


def _init_json(monkeypatch, tmp_path: Path, argv: list[str]) -> dict:
    monkeypatch.chdir(tmp_path)
    buffer = io.StringIO()
    with redirect_stdout(buffer):
        code = cli.main(argv)
    assert code == 0, f"init exited {code}"
    return json.loads(buffer.getvalue())


def test_tty_all_defaults_land_in_toml(tmp_path, monkeypatch, capsys) -> None:
    _tty(monkeypatch, ["", "", "", ""])
    payload = _init_json(monkeypatch, tmp_path, ["--json", "init"])
    toml_text = (tmp_path / ".mloop" / "mloop.toml").read_text(encoding="utf-8")
    assert "# ① 改进什么 artifact: 未指定" in toml_text
    assert "# ② 怎么算变好 signal: tests" in toml_text
    defaults = load_run_defaults(tmp_path / ".mloop")
    assert defaults.budget_rounds == 8
    assert defaults.budget_tokens == 200000
    assert payload["wizard"] == {"asked": True, "artifact": "未指定", "signal": "tests"}
    err = capsys.readouterr().err
    assert "[1/4]" in err and "[4/4]" in err


def test_tty_custom_answers_written_and_consumed(tmp_path, monkeypatch) -> None:
    _tty(monkeypatch, ["src/calculator.py", "metric", "", "12,300000"])
    payload = _init_json(monkeypatch, tmp_path, ["--json", "init"])
    toml_text = (tmp_path / ".mloop" / "mloop.toml").read_text(encoding="utf-8")
    assert "# ① 改进什么 artifact: src/calculator.py" in toml_text
    assert "rounds = 12" in toml_text
    assert "tokens = 300000" in toml_text
    # the M4 three-layer consumer must read the written values back (toml layer)
    defaults = load_run_defaults(tmp_path / ".mloop")
    assert defaults.budget_rounds == 12
    assert defaults.budget_tokens == 300000
    assert payload["defaults"] == {"budget_rounds": 12, "budget_tokens": 300000}
    assert payload["wizard"] == {"asked": True, "artifact": "src/calculator.py", "signal": "metric"}


def test_non_tty_silent_with_byte_identical_template(tmp_path, monkeypatch) -> None:
    _no_input(monkeypatch)
    _init_json(monkeypatch, tmp_path, ["--json", "init"])
    toml_text = (tmp_path / ".mloop" / "mloop.toml").read_text(encoding="utf-8")
    assert toml_text == cli.MLOOP_TOML_TEMPLATE


def test_yes_flag_skips_wizard_even_on_tty(tmp_path, monkeypatch) -> None:
    _tty(monkeypatch, [])  # any input() call fails loudly
    payload = _init_json(monkeypatch, tmp_path, ["--json", "init", "--yes"])
    toml_text = (tmp_path / ".mloop" / "mloop.toml").read_text(encoding="utf-8")
    assert toml_text == cli.MLOOP_TOML_TEMPLATE
    assert payload["wizard"]["asked"] is False


def test_invalid_signal_reprompts_then_accepts(tmp_path, monkeypatch) -> None:
    _tty(monkeypatch, ["src/a.py", "bogus", "claims", "", ""])
    _init_json(monkeypatch, tmp_path, ["--json", "init"])
    toml_text = (tmp_path / ".mloop" / "mloop.toml").read_text(encoding="utf-8")
    assert "# ② 怎么算变好 signal: claims" in toml_text


def test_invalid_budget_reprompts_then_accepts(tmp_path, monkeypatch) -> None:
    _tty(monkeypatch, ["", "", "", "abc", "12,", "0", "5"])
    _init_json(monkeypatch, tmp_path, ["--json", "init"])
    defaults = load_run_defaults(tmp_path / ".mloop")
    assert defaults.budget_rounds == 5
    assert defaults.budget_tokens == 200000


def test_budget_rounds_only_keeps_default_tokens(tmp_path, monkeypatch) -> None:
    _tty(monkeypatch, ["", "", "", "30"])
    _init_json(monkeypatch, tmp_path, ["--json", "init"])
    defaults = load_run_defaults(tmp_path / ".mloop")
    assert defaults.budget_rounds == 30
    assert defaults.budget_tokens == 200000


def test_eof_cancels_without_half_skeleton(tmp_path, monkeypatch) -> None:
    def eof(prompt: str = "") -> str:
        raise EOFError

    monkeypatch.setattr(sys, "stdin", _Tty(""))
    monkeypatch.setattr("builtins.input", eof)
    monkeypatch.chdir(tmp_path)
    assert cli.main(["init"]) == 2
    assert not (tmp_path / ".mloop").exists()


def test_ctrl_c_cancels_without_half_skeleton(tmp_path, monkeypatch) -> None:
    def interrupted(prompt: str = "") -> str:
        raise KeyboardInterrupt

    monkeypatch.setattr(sys, "stdin", _Tty(""))
    monkeypatch.setattr("builtins.input", interrupted)
    monkeypatch.chdir(tmp_path)
    assert cli.main(["init"]) == 2
    assert not (tmp_path / ".mloop").exists()
