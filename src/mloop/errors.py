"""Kernel exceptions (spec 5.2/6.2 boundary outcomes)."""

from __future__ import annotations


class MLoopError(Exception):
    """Base for all MLoop-raised errors."""


class ModelCallError(MLoopError):
    """Model call failed after retries; carries no provider secrets."""


class ConfigError(MLoopError):
    """Workspace config file exists but is malformed (mloop.toml reader)."""


class AgentLoopInterrupted(MLoopError):
    """User interrupted the loop via interrupt_check."""

    def __init__(self, reason: str = "interrupted") -> None:
        super().__init__(reason)
        self.reason = reason


class WaitingForUserInput(MLoopError):
    """A tool requested human input; loop pauses gracefully."""

    def __init__(self, prompt: str, payload: dict | None = None) -> None:
        super().__init__(prompt)
        self.prompt = prompt
        self.payload: dict = payload or {}
