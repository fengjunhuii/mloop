"""LLMConfig + provider alias normalization (TASK-4B, ITEM-3).

Key discipline: api_key is excluded from repr/str so it can never leak into
logs or error messages; it only travels inside request headers.
"""

from __future__ import annotations

from dataclasses import dataclass, field

API_WHITELIST = ("openai-chat-completions", "anthropic-messages")
ALIASES = {"zhipu": "openai-chat-completions"}
ZHIPU_DEFAULT_BASE_URL = "https://open.bigmodel.cn/api/paas/v4/"


@dataclass(frozen=True)
class LLMConfig:
    """One provider binding. api is the normalized alias after __post_init__."""

    api: str
    model: str
    api_key: str = field(default="", repr=False, compare=False)
    base_url: str | None = None
    timeout_seconds: float = 600.0
    max_tokens: int | None = None
    headers: dict[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.model:
            raise ValueError("LLMConfig.model must be non-empty")
        alias = self.api
        normalized = ALIASES.get(alias, alias)
        if normalized not in API_WHITELIST:
            expected = ", ".join(sorted(set(API_WHITELIST) | set(ALIASES)))
            raise ValueError(f"unknown api alias: {alias!r}; expected one of: {expected}")
        object.__setattr__(self, "api", normalized)
        if (
            normalized == "openai-chat-completions"
            and alias == "zhipu"
            and self.base_url is None
        ):
            object.__setattr__(self, "base_url", ZHIPU_DEFAULT_BASE_URL)
