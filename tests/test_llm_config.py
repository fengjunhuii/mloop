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
