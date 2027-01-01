"""TASK-4B B1: LLMConfig alias normalization + key discipline."""

import pytest

from mloop.llm.config import ZHIPU_DEFAULT_BASE_URL, LLMConfig


def test_zhipu_alias_normalizes_to_openai_with_default_base_url() -> None:
    config = LLMConfig(api="zhipu", model="glm-4.7")
    assert config.api == "openai-chat-completions"
    assert config.base_url == ZHIPU_DEFAULT_BASE_URL


def test_zhipu_custom_base_url_is_kept() -> None:
    config = LLMConfig(api="zhipu", model="glm-4.7", base_url="https://gw.local/v4/")
    assert config.base_url == "https://gw.local/v4/"


def test_both_canonical_apis_accepted_unchanged() -> None:
    openai_cfg = LLMConfig(api="openai-chat-completions", model="gpt-5")
    anthropic_cfg = LLMConfig(api="anthropic-messages", model="claude-sonnet-5-5")
    assert openai_cfg.api == "openai-chat-completions"
    assert anthropic_cfg.api == "anthropic-messages"
    assert openai_cfg.base_url is None  # no implicit default for canonical names


def test_unknown_alias_rejected_with_whitelist_hint() -> None:
    with pytest.raises(ValueError, match="unknown api alias"):
        LLMConfig(api="gemini", model="x")


def test_empty_model_rejected() -> None:
    with pytest.raises(ValueError, match="model"):
        LLMConfig(api="zhipu", model="")


def test_timeout_defaults_to_600() -> None:
    assert LLMConfig(api="zhipu", model="glm-4.7").timeout_seconds == 600.0


def test_api_key_never_in_repr() -> None:
    config = LLMConfig(api="zhipu", model="glm-4.7", api_key="sk-super-secret-key")
    rendered = repr(config)
    assert "sk-super-secret-key" not in rendered
    assert "glm-4.7" in rendered
# ---------------------------------------------------------------- AC-M4-11: MLOOP_LIVE_MODEL switch


def test_ac_m4_11_real_provider_refused_without_live_switch(monkeypatch) -> None:
    from mloop.cli import UsageError, _build_model_client

    monkeypatch.delenv("MLOOP_LIVE_MODEL", raising=False)
    monkeypatch.setenv("MLOOP_LLM_CONFIG", "whatever.json")
    with pytest.raises(UsageError, match="MLOOP_LIVE_MODEL"):
        _build_model_client()


def test_ac_m4_11_live_switch_with_external_config_constructs_offline(monkeypatch, tmp_path) -> None:
    import json

    from mloop.cli import _build_model_client

    monkeypatch.setenv("MLOOP_LIVE_MODEL", "1")
    config_file = tmp_path / "llm.json"
    config_file.write_text(json.dumps({"api": "zhipu", "model": "glm-4.7"}), encoding="utf-8")
    monkeypatch.setenv("MLOOP_LLM_CONFIG", str(config_file))
    client = _build_model_client()
    assert client.config.api == "openai-chat-completions"  # zhipu alias normalized
    assert client.config.base_url == ZHIPU_DEFAULT_BASE_URL


def test_ac_m4_11_live_switch_without_config_still_refused(monkeypatch) -> None:
    from mloop.cli import UsageError, _build_model_client

    monkeypatch.setenv("MLOOP_LIVE_MODEL", "1")
    monkeypatch.delenv("MLOOP_LLM_CONFIG", raising=False)
    with pytest.raises(UsageError, match="MLOOP_LLM_CONFIG"):
        _build_model_client()
